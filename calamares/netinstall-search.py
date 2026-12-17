#!/usr/bin/env python3
"""Adds a search box to Calamares' netinstall page (the "Apps" step).

Usage: netinstall-search.py <calamares source dir>
Edits src/modules/netinstall/NetInstallPage.{h,cpp} in place. Exits non-zero,
changing nothing, if the source doesn't look like expected, so the build can
fall back to the unmodified installer.
"""
import sys, pathlib

d = pathlib.Path(sys.argv[1]) / "src/modules/netinstall"
h, cpp = d / "NetInstallPage.h", d / "NetInstallPage.cpp"
H, C = h.read_text(), cpp.read_text()

def sub(text, old, new, what):
    if text.count(old) != 1:
        sys.exit(f"netinstall-search: can't find {what}; leaving the source unchanged")
    return text.replace(old, new)

H = sub(H, "class QNetworkReply;", "class QNetworkReply;\nclass QSortFilterProxyModel;", "forward declarations")
H = sub(H, "    Ui::Page_NetInst* ui;", "    Ui::Page_NetInst* ui;\n    QSortFilterProxyModel* m_searchProxy = nullptr;", "page members")

C = sub(C, "#include <QHeaderView>", "#include <QHeaderView>\n#include <QLineEdit>\n#include <QSortFilterProxyModel>\n#include <QVBoxLayout>", "includes")
C = sub(C, "    ui->groupswidget->setModel( c->model() );", r'''    // Kabalos OS: search box above the list
    m_searchProxy = new QSortFilterProxyModel( this );
    m_searchProxy->setSourceModel( c->model() );
    m_searchProxy->setFilterCaseSensitivity( Qt::CaseInsensitive );
    m_searchProxy->setFilterKeyColumn( -1 );  // match names and descriptions
    m_searchProxy->setRecursiveFilteringEnabled( true );
#if QT_VERSION >= QT_VERSION_CHECK( 6, 0, 0 )
    m_searchProxy->setAutoAcceptChildRows( true );  // searching a category shows its apps
#endif
    ui->groupswidget->setModel( m_searchProxy );
    auto* search = new QLineEdit( this );
    search->setPlaceholderText( tr( "Search apps, e.g. steam, discord, obs" ) );
    search->setClearButtonEnabled( true );
    if ( auto* box = qobject_cast< QVBoxLayout* >( layout() ) )
    {
        box->insertWidget( 1, search );
    }
    connect( search,
             &QLineEdit::textChanged,
             this,
             [ this ]( const QString& text )
             {
                 m_searchProxy->setFilterFixedString( text.trimmed() );
                 if ( text.trimmed().isEmpty() )
                 {
                     ui->groupswidget->collapseAll();
                     expandGroups();
                 }
                 else
                 {
                     ui->groupswidget->expandAll();
                 }
             } );''', "the model setup")
C = sub(C, "            ui->groupswidget->setExpanded( index, true );",
        "            ui->groupswidget->setExpanded( m_searchProxy ? m_searchProxy->mapFromSource( index ) : index, true );",
        "expandGroups")
h.write_text(H); cpp.write_text(C)
print("netinstall-search: search box added")
