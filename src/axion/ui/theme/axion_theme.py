from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication


AXION_QSS = r'''
    QWidget {
        background: #020304;
        color: #F5F5F5;
        font-family: "Inter", "Segoe UI", Arial;
    }

    QMainWindow {
        background: #020304;
    }

    QStatusBar {
        background: #020304;
        color: #A1A1AA;
        border-top: 1px solid rgba(245, 245, 245, 0.05);
    }

    QWidget#axionBootWindow {
        background: #000000;
        border: none;
    }

    QFrame#bootFrame {
        background: transparent;
        border: none;
    }

    QLabel#bootTitle {
        color: rgba(245, 245, 245, 0.88);
        font-size: 15px;
        font-weight: 500;
        letter-spacing: 4px;
        background: transparent;
    }

    QLabel#bootLogoImage {
        background: transparent;
    }

    QWidget#dashboardRoot,
    QWidget#dashboardMain {
        background: qradialgradient(cx:0.54, cy:0.27, radius:0.86, stop:0 rgba(10,132,255,0.055), stop:0.34 #020304, stop:1 #000000);
    }

    QFrame#dashboardSidebar {
        background: rgba(2, 3, 4, 0.96);
        border-right: 1px solid rgba(245, 245, 245, 0.055);
    }

    QFrame#sidebarDivider,
    QFrame#hubDivider {
        background: rgba(245, 245, 245, 0.055);
        border: none;
    }

    QLabel#sidebarItem {
        color: #A1A1AA;
        background: transparent;
        border: none;
        padding: 9px 0px;
        font-size: 14px;
        font-weight: 500;
    }

    QLabel#sidebarItem:hover {
        color: #F5F5F5;
    }

    QLabel#sidebarBuild {
        color: #A1A1AA;
        background: transparent;
        border: none;
        padding-top: 10px;
        font-size: 11px;
        font-weight: 600;
        letter-spacing: 1px;
    }

    QFrame#dashboardHub {
        background: transparent;
        border: none;
        border-radius: 0px;
    }

    QLabel#brandTitle {
        color: #F5F5F5;
        font-size: 32px;
        font-weight: 500;
        letter-spacing: 8px;
        background: transparent;
    }

    QLabel#dashboardSubtitle {
        color: #D7D7D7;
        font-size: 18px;
        font-weight: 400;
        letter-spacing: 2px;
        background: transparent;
    }

    QLabel#dashboardHeroLogo,
    QLabel#sidebarLogo {
        background: transparent;
        border: none;
    }

    QLabel#sectionTitle {
        color: #F5F5F5;
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 1px;
    }

    QLabel#emptyState,
    QLabel#dashboardStatus,
    QLabel#panelText,
    QLabel#heroDescription {
        background: transparent;
        border: none;
        color: #A1A1AA;
        font-size: 13px;
        font-weight: 650;
        line-height: 145%;
        padding: 0px;
        margin: 0px;
    }

    QLineEdit {
        background: rgba(2, 3, 4, 0.78);
        color: #F5F5F5;
        border: 1px solid rgba(245, 245, 245, 0.075);
        border-radius: 10px;
        min-height: 44px;
        padding: 0 14px;
        font-size: 13px;
        font-weight: 500;
    }

    QLineEdit:hover {
        background: rgba(8, 8, 8, 0.88);
    }

    QLineEdit:focus {
        border: 1px solid rgba(10, 132, 255, 0.58);
        background: #020304;
    }

    QPushButton {
        border-radius: 10px;
        padding: 0 16px;
        min-height: 42px;
        font-size: 13px;
        font-weight: 700;
    }

    QPushButton#primaryButton {
        background: rgba(10, 132, 255, 0.18);
        color: #F5F5F5;
        border: 1px solid rgba(10, 132, 255, 0.52);
    }

    QPushButton#primaryButton:hover {
        background: rgba(10, 132, 255, 0.28);
        border: 1px solid rgba(10, 132, 255, 0.82);
    }

    QPushButton#sidebarNavButton,
    QPushButton#secondaryButton,
    QPushButton#ghostButton,
    QPushButton#continueProjectButton,
    QPushButton#recentProjectButton,
    QPushButton#projectOpenButton,
    QPushButton#projectCardButton {
        background: rgba(8, 8, 8, 0.64);
        color: #F5F5F5;
        border: 1px solid rgba(245, 245, 245, 0.07);
        text-align: center;
    }

    QPushButton#sidebarNavButton[active="true"] {
        color: #F5F5F5;
        border-left: 2px solid #0A84FF;
        padding-left: 12px;
        background: rgba(10, 132, 255, 0.06);
    }

    QPushButton#continueProjectButton {
        min-height: 50px;
        font-size: 15px;
        border: 1px solid rgba(10, 132, 255, 0.36);
        background: rgba(2, 3, 4, 0.72);
    }

    QPushButton#recentProjectButton {
        text-align: left;
        min-height: 42px;
        color: #A1A1AA;
    }

    QPushButton#dangerButton {
        background: #160606;
        color: #F5F5F5;
        border: 1px solid rgba(255, 80, 80, 0.25);
        border-radius: 12px;
        min-height: 42px;
        font-size: 12px;
        font-weight: 700;
    }

    QPushButton#dangerButton:hover {
        background: #2A0A0A;
        border: 1px solid rgba(255, 80, 80, 0.65);
    }

    QPushButton#ghostButton {
        background: transparent;
        border: 1px solid transparent;
        color: #A1A1AA;
    }

    QPushButton#sidebarNavButton:hover,
    QPushButton#secondaryButton:hover,
    QPushButton#ghostButton:hover,
    QPushButton#continueProjectButton:hover,
    QPushButton#recentProjectButton:hover,
    QPushButton#projectOpenButton:hover,
    QPushButton#projectCardButton:hover {
        background: rgba(10, 132, 255, 0.085);
        border: 1px solid rgba(10, 132, 255, 0.45);
        color: #F5F5F5;
    }

    QFrame#heroPanel,
    QFrame#dashboardPanel,
    QFrame#dashboardPanelAccent {
        background: rgba(2, 3, 4, 0.56);
        border: 1px solid rgba(245, 245, 245, 0.06);
        border-radius: 10px;
    }

    QFrame#dashboardPanelAccent {
        border: 1px solid rgba(10, 132, 255, 0.28);
    }

    QFrame#editorTopBar {
        background: #020304;
        border-bottom: 1px solid rgba(245, 245, 245, 0.055);
        min-height: 50px;
        max-height: 58px;
    }

    QLabel#editorBrand {
        color: #F5F5F5;
        font-size: 18px;
        font-weight: 500;
        letter-spacing: 5px;
        background: transparent;
        padding-right: 8px;
    }

    QLabel#editorProjectTitle {
        color: #F5F5F5;
        font-size: 17px;
        font-weight: 700;
        background: transparent;
    }

    QLabel#editorProjectClient {
        color: #A1A1AA;
        font-size: 11px;
        font-weight: 700;
        background: transparent;
    }

    QFrame#editorSidePanel {
        background: #020304;
        border: 1px solid rgba(245, 245, 245, 0.055);
        border-radius: 10px;
        margin: 0px;
    }

    QLabel#panelTitle {
        color: #F5F5F5;
        font-size: 16px;
        font-weight: 700;
    }

    QLabel#composerPanelTitle {
        color: #0A84FF;
        font-size: 17px;
        font-weight: 800;
        letter-spacing: 0px;
    }

    QLabel#composerTabActive {
        background: rgba(10, 132, 255, 0.16);
        color: #F5F5F5;
        border: 1px solid rgba(10, 132, 255, 0.46);
        border-radius: 8px;
        min-height: 34px;
        padding: 0 12px;
        font-size: 12px;
        font-weight: 800;
    }

    QFrame#composerTopNav {
        background: rgba(2, 3, 4, 0.42);
        border: 1px solid rgba(10, 132, 255, 0.18);
        border-radius: 10px;
        padding: 8px;
    }

    QPushButton#composerTopNavButton {
        background: rgba(10, 132, 255, 0.12);
        color: #F5F5F5;
        border: 1px solid rgba(10, 132, 255, 0.34);
        border-radius: 8px;
        padding: 0px 10px;
        font-size: 11px;
        font-weight: 800;
        text-align: center;
    }

    QPushButton#composerTopNavButton:hover {
        background: rgba(10, 132, 255, 0.24);
        border: 1px solid rgba(10, 132, 255, 0.56);
    }

    QPushButton#composerTopNavButton:pressed {
        background: rgba(10, 132, 255, 0.34);
    }


    QPushButton#secondaryButton,
    QPushButton#dangerButton,
    QPushButton#primaryButton {
        min-height: 44px;
        padding: 0 14px;
        font-size: 12px;
        font-weight: 800;
    }

    QFrame#composerFooter {
        background: #020304;
        border-top: 1px solid rgba(245, 245, 245, 0.08);
    }

    QFrame#composerSection {
        background: rgba(8, 12, 18, 0.82);
        border: 1px solid rgba(10, 132, 255, 0.20);
        border-radius: 8px;
    }

    QFrame#composerSection QPushButton#sectionToggleButton {
        background: transparent;
        color: #0A84FF;
        border: none;
        min-height: 28px;
        padding: 0;
        text-align: left;
        font-size: 12px;
        font-weight: 800;
    }

    QFrame#composerMiniCard,
    QFrame#composerMiniCardAccent {
        background: rgba(8, 12, 18, 0.46);
        border: 1px solid rgba(245, 245, 245, 0.08);
        border-radius: 10px;
    }

    QFrame#composerMiniCardAccent {
        border: 1px solid rgba(10, 132, 255, 0.34);
        background: rgba(10, 132, 255, 0.07);
    }

    QFrame#composerMiniCard QLabel,
    QFrame#composerMiniCardAccent QLabel {
        background: transparent;
        border: none;
    }

    QLabel#composerMiniTitle {
        background: transparent;
        border: none;
        color: #0A84FF;
        font-size: 10px;
        font-weight: 800;
        text-transform: uppercase;
        padding: 0px;
        margin: 0px;
    }

    QLabel#composerMiniValue {
        background: transparent;
        border: none;
        color: #F5F5F5;
        font-size: 12px;
        font-weight: 800;
        line-height: 17px;
        padding: 0px;
        margin: 0px;
    }



    QFrame#composerMiniCard QPushButton,
    QFrame#composerMiniCardAccent QPushButton {
        min-height: 48px;
        padding: 0 8px;
        font-size: 12px;
        font-weight: 800;
    }

    QFrame#assetStatusCard {
        background: transparent;
        border: none;
        border-radius: 0px;
        padding: 0px;
        min-height: 38px;
    }

    QLabel#assetStatusTitle {
        background: transparent;
        color: #0A84FF;
        font-size: 10px;
        font-weight: 800;
        letter-spacing: 0.2px;
        text-transform: uppercase;
        padding: 0px;
        margin: 0px;
    }

    QLabel#assetStatusValue {
        background: transparent;
        color: #F5F5F5;
        font-size: 12px;
        font-weight: 800;
        padding: 0px;
        margin: 0px;
        line-height: 16px;
    }

    QFrame#sideButtonGridHost {
        background: transparent;
        border: none;
        padding: 0px;
        margin: 0px;
    }

    QLabel#vehiclePreviewBox {
        border: 1px solid rgba(10, 132, 255, 0.36);
        border-radius: 8px;
        padding: 10px;
        background: rgba(245, 247, 250, 0.96);
        color: #64748B;
        font-size: 11px;
        font-weight: 800;
    }

    QFrame#canvasArea {
        background: #000000;
        border: 1px solid rgba(245, 245, 245, 0.055);
        border-radius: 10px;
        margin: 0px;
    }

    QScrollArea#canvasScrollArea {
        background: #000000;
        border: none;
    }

    QScrollArea {
        background: transparent;
        border: none;
    }
    QScrollBar:vertical {
        background: transparent;
        width: 8px;
        margin: 6px 2px 6px 2px;
        border-radius: 4px;
    }
    QScrollBar::handle:vertical {
        background: rgba(100, 116, 139, 0.72);
        border-radius: 4px;
        min-height: 44px;
    }
    QScrollBar::handle:vertical:hover { background: rgba(148, 163, 184, 0.92); }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; background: transparent; }
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
    QScrollBar:horizontal {
        background: transparent;
        height: 8px;
        margin: 2px 6px 2px 6px;
        border-radius: 4px;
    }
    QScrollBar::handle:horizontal {
        background: rgba(100, 116, 139, 0.72);
        border-radius: 4px;
        min-width: 44px;
    }
    QScrollBar::handle:horizontal:hover { background: rgba(148, 163, 184, 0.92); }
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0px; background: transparent; }
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }

    QLabel#canvasBadge {
        background: rgba(10, 132, 255, 0.10);
        color: #0A84FF;
        border-radius: 8px;
        padding: 6px 10px;
        font-size: 12px;
        font-weight: 700;
    }

    QPushButton#sidebarNavButton {
        text-align: left;
        min-height: 42px;
        padding-left: 12px;
        background: transparent;
        border: 1px solid transparent;
        color: #A1A1AA;
    }

    QPushButton#sidebarNavButton[active="true"] {
        color: #F5F5F5;
        border-left: 2px solid #0A84FF;
        background: rgba(10, 132, 255, 0.06);
    }

    QTreeWidget#libraryTree {
        background: #020304;
        color: #F5F5F5;
        border: 1px solid rgba(245, 245, 245, 0.06);
        border-radius: 8px;
        padding: 8px;
        font-size: 12px;
        font-weight: 700;
    }

    QTreeWidget#libraryTree::item {
        min-height: 28px;
        padding: 4px;
        border-radius: 6px;
    }

    QTreeWidget#libraryTree::item:hover {
        background: rgba(10, 132, 255, 0.07);
        color: #FFFFFF;
    }

    QTreeWidget#libraryTree::item:selected {
        background: rgba(10, 132, 255, 0.36);
        color: #FFFFFF;
        border-radius: 8px;
    }



    QFrame#inspectorSection {
        background: rgba(8, 8, 8, 0.62);
        border: 1px solid rgba(245,245,245,0.055);
        border-radius: 10px;
        margin-top: 6px;
    }
    QWidget#inspectorSectionContent {
        background: transparent;
    }
    QPushButton#sectionToggleButton {
        background: transparent;
        color: #F5F5F5;
        border: none;
        border-radius: 8px;
        min-height: 40px;
        padding: 0 12px;
        text-align: left;
        font-size: 13px;
        font-weight: 700;
    }
    QPushButton#sectionToggleButton:hover {
        background: rgba(10,132,255,0.14);
    }

    QLabel#fieldLabel {
        background: transparent;
        border: none;
        color: #94A3B8;
        font-size: 11px;
        font-weight: 800;
        margin-top: 6px;
        padding: 0px;
        text-transform: uppercase;
    }

    QCheckBox#inspectorCheck {
        background: transparent;
        color: #F5F5F5;
        font-size: 12px;
        font-weight: 600;
        spacing: 8px;
        min-height: 28px;
    }

    QComboBox#inspectorCombo {
        background: #080808;
        color: #F5F5F5;
        border: 1px solid rgba(10, 132, 255, 0.28);
        border-radius: 12px;
        min-height: 38px;
        padding: 0 12px;
        font-size: 13px;
        font-weight: 600;
    }
    QComboBox#inspectorCombo:hover {
        border: 1px solid rgba(10, 132, 255, 0.72);
        background: #020304;
    }

    QFrame#pdfPreviewPage {
        background: #111111;
        border: 1px solid rgba(245, 247, 250, 0.12);
        border-radius: 18px;
    }

    QLabel#pdfPreviewImage {
        background: #F5F5F5;
        border: 1px solid #CBD5E1;
        border-radius: 10px;
    }
    QDialog {
        background: #080808;
        border: 1px solid rgba(10, 132, 255, 0.35);
        border-radius: 18px;
    }
    QDialog QLabel {
        background: transparent;
        color: #F5F5F5;
    }
    QMessageBox, QMessageBox#premiumDialog {
        background: #080808;
        border: 1px solid rgba(10, 132, 255, 0.32);
        border-radius: 20px;
        padding: 14px;
    }
    QMessageBox QLabel {
        color: #F5F5F5;
        background: transparent;
        font-size: 13px;
        font-weight: 500;
    }
    QMessageBox QPushButton {
        background: #0A84FF;
        color: #FFFFFF;
        border-radius: 12px;
        min-width: 96px;
        min-height: 38px;
        font-weight: 700;
    }
    QMenu {
        background: #080808;
        color: #F5F5F5;
        border: 1px solid rgba(245,247,250,0.12);
        border-radius: 12px;
        padding: 8px;
    }
    QMenu::item {
        padding: 9px 18px;
        border-radius: 8px;
    }
    QMenu::item:selected {
        background: #0A84FF;
        color: #FFFFFF;
    }
    QComboBox#inspectorCombo, QLineEdit#inspectorField {
        background: #080808;
        color: #F5F5F5;
        border: 1px solid rgba(245,247,250,0.14);
        border-radius: 12px;
        min-height: 38px;
        padding: 0 12px;
    }

    QDialog#axionDialog {
        background: #020304;
        border: 1px solid rgba(10, 132, 255, 0.28);
        border-radius: 20px;
    }
    QDialog#axionDialog QLabel {
        background: transparent;
    }
    QLabel#imageRecoveryTitle {
        color: #FFFFFF;
        font-size: 22px;
        font-weight: 700;
        letter-spacing: 2px;
    }
    QLabel#imageRecoverySummary {
        color: #0A84FF;
        font-size: 14px;
        font-weight: 700;
    }
    QLabel#imageRecoveryNote {
        color: #CBD5E1;
        background: #080808;
        border: 1px solid rgba(10, 132, 255, 0.22);
        border-radius: 12px;
        padding: 12px;
        font-size: 12px;
        font-weight: 700;
    }
    QScrollArea#imageRecoveryScroll,
    QWidget#imageRecoveryContent {
        background: transparent;
        border: none;
    }
    QFrame#imageRecoveryCard {
        background: #020304;
        border: 1px solid rgba(148, 163, 184, 0.18);
        border-left: 4px solid #0A84FF;
        border-radius: 16px;
    }
    QLabel#imageRecoveryPreview {
        background: #FFFFFF;
        color: #64748B;
        border: 1px solid #CBD5E1;
        border-radius: 12px;
        font-size: 10px;
        font-weight: 700;
    }
    QLabel#imageRecoveryCode {
        color: #0A84FF;
        font-size: 14px;
        font-weight: 700;
    }
    QLabel#imageRecoveryDescription {
        color: #FFFFFF;
        font-size: 13px;
        font-weight: 600;
    }
    QLabel#imageRecoveryMeta,
    QLabel#imageRecoveryQuery,
    QLabel#imageRecoveryPrompt {
        color: #94A3B8;
        font-size: 11px;
        font-weight: 700;
    }
    QLabel#imageRecoveryPrompt {
        color: #F5F5F5;
        background: rgba(2, 6, 23, 0.62);
        border: 1px solid rgba(10, 132, 255, 0.16);
        border-radius: 10px;
        padding: 8px;
    }
    QLabel#imageRecoveryState {
        color: #FBBF24;
        font-size: 11px;
        font-weight: 700;
    }
    QLabel#imageRecoveryState[applied="true"] {
        color: #34D399;
    }
    QDialogButtonBox QPushButton {
        background: #0A84FF;
        color: #FFFFFF;
        border: 1px solid #0A84FF;
        border-radius: 12px;
        min-height: 38px;
        min-width: 100px;
        font-weight: 700;
    }
    QFrame#editorTopBar QPushButton {
        min-height: 40px;
        padding: 0 14px;
        border-radius: 13px;
        font-size: 12px;
    }
    QPushButton#copyButton {
        background: #080808;
        color: #F5F5F5;
        border: 1px solid rgba(10, 132, 255, 0.18);
        border-radius: 11px;
        min-height: 34px;
        padding: 0 12px;
        font-size: 11px;
        font-weight: 700;
    }
    QPushButton#copyButton:hover {
        background: #020304;
        border: 1px solid rgba(10, 132, 255, 0.70);
        color: #FFFFFF;
    }
    QTreeWidget#libraryTree::item {
        outline: none;
    }
    QScrollArea > QWidget > QWidget {
        background: transparent;
    }
    QWidget#editorRoot {
        background: #020304;
    }


    QWidget#dashboardMain QLabel,
    QFrame#dashboardHub QLabel {
        background: transparent;
    }
    QWidget#dashboardMain QLineEdit {
        background: rgba(3, 7, 18, 0.92);
    }
    QScrollArea#recentProjectsScroll,
    QWidget#recentProjectsBox {
        background: transparent;
        border: none;
    }



    QLabel#themePreviewHint {
        background: rgba(10,132,255,0.12);
        color: #F5F5F5;
        border: 1px solid rgba(10,132,255,0.30);
        border-radius: 14px;
        padding: 12px;
        font-size: 13px;
        font-weight: 700;
    }

    QComboBox QAbstractItemView {
        background: #020304;
        color: #F5F5F5;
        border: 1px solid rgba(10,132,255,0.35);
        selection-background-color: #0A84FF;
        selection-color: #FFFFFF;
        padding: 6px;
        outline: none;
    }

    QScrollArea#recentProjectsScroll {
        background: transparent;
        border: 1px solid rgba(245,247,250,0.08);
        border-radius: 14px;
    }

    QWidget#recentProjectsBox {
        background: transparent;
    }

    QLineEdit#inspectorField:hover, QComboBox#inspectorCombo:hover {
        border: 1px solid rgba(10,132,255,0.75);
    }

    /* AXION V10 Premium Shell / Preview pass */
    QWidget#editorRoot {
        background: qradialgradient(cx:0.50, cy:0.0, radius:1.0, stop:0 rgba(17,24,39,0.58), stop:0.38 #05070B, stop:1 #010204);
    }

    QFrame#editorTopBar {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #070B12, stop:0.55 #0B1018, stop:1 #05070B);
        border-bottom: 1px solid rgba(148,163,184,0.16);
        min-height: 72px;
        max-height: 82px;
    }

    QFrame#editorBrandBlock {
        background: transparent;
        border: none;
    }

    QLabel#editorBrandMark {
        color: #0A84FF;
        background: transparent;
        font-size: 18px;
        font-weight: 900;
    }

    QLabel#editorBuildBadge {
        color: #93C5FD;
        background: rgba(10,132,255,0.16);
        border: 1px solid rgba(10,132,255,0.28);
        border-radius: 6px;
        padding: 4px 9px;
        font-size: 11px;
        font-weight: 800;
    }

    QFrame#editorTopGroup {
        background: rgba(15,23,42,0.56);
        border: 1px solid rgba(148,163,184,0.12);
        border-radius: 8px;
    }

    QLabel#editorTopGroupLabel {
        color: rgba(226,232,240,0.64);
        background: transparent;
        font-size: 10px;
        font-weight: 800;
        letter-spacing: 0.7px;
    }

    QPushButton#topNavButton {
        background: transparent;
        color: #F8FAFC;
        border: 1px solid transparent;
        border-radius: 7px;
        padding: 0px 10px;
        min-height: 32px;
        font-size: 12px;
        font-weight: 800;
    }

    QPushButton#topNavButton:hover {
        background: rgba(10,132,255,0.12);
        border: 1px solid rgba(10,132,255,0.32);
        color: #FFFFFF;
    }

    QFrame#editorSidePanel {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(15,23,42,0.78), stop:1 rgba(2,6,23,0.94));
        border: 1px solid rgba(148,163,184,0.14);
        border-radius: 10px;
    }

    QFrame#canvasArea {
        background: rgba(15,23,42,0.42);
        border: 1px solid rgba(148,163,184,0.10);
        border-radius: 10px;
    }

    QFrame#previewToolbar {
        background: rgba(2,6,23,0.72);
        border: 1px solid rgba(148,163,184,0.12);
        border-radius: 10px;
    }

    QPushButton#previewNavButton {
        min-width: 36px;
        max-width: 36px;
        min-height: 32px;
        background: rgba(15,23,42,0.88);
        color: #E5E7EB;
        border: 1px solid rgba(148,163,184,0.18);
        border-radius: 16px;
        font-size: 18px;
        font-weight: 900;
        padding: 0px;
    }

    QPushButton#previewNavButton:hover {
        background: rgba(10,132,255,0.20);
        border: 1px solid rgba(10,132,255,0.48);
        color: #FFFFFF;
    }

    QLabel#toolbarTinyLabel {
        color: #94A3B8;
        background: transparent;
        font-size: 10px;
        font-weight: 900;
        letter-spacing: 0.8px;
    }

    QLabel#canvasBadge {
        background: rgba(15,23,42,0.92);
        color: #E5E7EB;
        border: 1px solid rgba(148,163,184,0.18);
        border-radius: 9px;
        padding: 8px 12px;
        font-size: 12px;
        font-weight: 800;
    }

    QScrollArea#canvasScrollArea,
    QWidget#canvasContent {
        background: qradialgradient(cx:0.5, cy:0.18, radius:0.82, stop:0 rgba(226,232,240,0.18), stop:0.45 rgba(15,23,42,0.40), stop:1 rgba(2,6,23,0.82));
        border: none;
    }

    QFrame#pdfPreviewPage {
        background: #F8FAFC;
        border: 1px solid rgba(255,255,255,0.60);
        border-radius: 10px;
    }

    QLabel#pdfPreviewImage {
        background: #FFFFFF;
        border: none;
        border-radius: 7px;
    }

    QTreeWidget#libraryTree {
        background: transparent;
        border: none;
        outline: none;
        padding: 6px 2px;
        alternate-background-color: transparent;
        selection-background-color: rgba(10,132,255,0.30);
        selection-color: #FFFFFF;
    }

    QTreeWidget#libraryTree::item {
        min-height: 31px;
        padding: 4px 8px;
        border-radius: 8px;
        color: #E5E7EB;
        font-size: 13px;
        font-weight: 700;
    }

    QTreeWidget#libraryTree::item:hover {
        background: rgba(148,163,184,0.08);
    }

    QTreeWidget#libraryTree::item:selected {
        background: rgba(10,132,255,0.34);
        border: 1px solid rgba(10,132,255,0.52);
        color: #FFFFFF;
    }

    QSlider#previewZoomSlider::groove:horizontal {
        height: 5px;
        border-radius: 3px;
        background: rgba(148,163,184,0.28);
    }

    QSlider#previewZoomSlider::sub-page:horizontal {
        background: #0A84FF;
        border-radius: 3px;
    }

    QSlider#previewZoomSlider::handle:horizontal {
        width: 16px;
        height: 16px;
        margin: -6px 0px;
        border-radius: 8px;
        background: #E5E7EB;
        border: 2px solid #0A84FF;
    }

    /* Fase 7 — AXION Premium UI shell */
    QWidget#editorRoot {
        background: qradialgradient(cx:0.48, cy:0.0, radius:1.0, stop:0 rgba(30,41,59,0.46), stop:0.34 #070B12, stop:1 #010308);
    }

    QFrame#editorTopBar {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #060A10, stop:0.48 #0A0F17, stop:1 #05070C);
        border-bottom: 1px solid rgba(148,163,184,0.16);
        min-height: 74px;
        max-height: 86px;
    }

    QFrame#editorBrandBlock {
        background: transparent;
        border: none;
        min-width: 178px;
    }

    QLabel#editorBrandMark {
        color: #1677FF;
        background: transparent;
        font-size: 20px;
        font-weight: 900;
    }

    QLabel#editorBrand {
        color: #F8FAFC;
        font-size: 17px;
        font-weight: 720;
        letter-spacing: 3px;
        background: transparent;
        padding-right: 4px;
    }

    QLabel#editorBuildBadge {
        color: #8EC5FF;
        background: rgba(18,92,190,0.30);
        border: 1px solid rgba(49,130,255,0.38);
        border-radius: 6px;
        padding: 5px 9px;
        font-size: 11px;
        font-weight: 750;
        letter-spacing: 0px;
    }

    QFrame#editorTopGroup {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(17,24,39,0.82), stop:1 rgba(10,15,24,0.92));
        border: 1px solid rgba(148,163,184,0.12);
        border-radius: 7px;
    }

    QFrame#editorTopGroup:hover {
        border: 1px solid rgba(96,165,250,0.23);
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(20,31,48,0.90), stop:1 rgba(9,14,23,0.96));
    }

    QLabel#editorTopGroupLabel {
        color: rgba(203,213,225,0.74);
        background: transparent;
        font-size: 10px;
        font-weight: 820;
        letter-spacing: 1px;
    }

    QLabel#editorProjectTitle {
        color: #F8FAFC;
        font-size: 13px;
        font-weight: 850;
        background: transparent;
    }

    QLabel#editorProjectClient {
        color: #AAB6C7;
        font-size: 11px;
        font-weight: 650;
        background: transparent;
    }

    QPushButton#topNavButton {
        background: transparent;
        color: #F8FAFC;
        border: 1px solid transparent;
        border-radius: 7px;
        min-height: 32px;
        padding: 0px 12px;
        font-size: 12px;
        font-weight: 780;
    }

    QPushButton#topNavButton:hover {
        background: rgba(37,99,235,0.18);
        border: 1px solid rgba(59,130,246,0.36);
        color: #FFFFFF;
    }

    QPushButton#topNavButton[active="true"] {
        background: rgba(10,132,255,0.20);
        border: 1px solid rgba(10,132,255,0.48);
        color: #FFFFFF;
    }

    QPushButton#primaryButton {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0B63CE, stop:1 #0753AE);
        color: #FFFFFF;
        border: 1px solid rgba(85,164,255,0.70);
        border-radius: 7px;
        font-size: 12px;
        font-weight: 850;
    }

    QPushButton#primaryButton:hover {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1478F2, stop:1 #0B63CE);
        border: 1px solid rgba(147,197,253,0.90);
    }

    QPushButton#secondaryButton,
    QPushButton#ghostButton {
        background: rgba(24,31,42,0.80);
        color: #F8FAFC;
        border: 1px solid rgba(148,163,184,0.13);
        border-radius: 7px;
    }

    QPushButton#secondaryButton:hover,
    QPushButton#ghostButton:hover {
        background: rgba(37,99,235,0.18);
        border: 1px solid rgba(59,130,246,0.38);
    }

    QPushButton#iconToolButton {
        min-width: 44px;
        max-width: 52px;
        min-height: 38px;
        padding: 0px 8px;
        background: rgba(24,31,42,0.86);
        color: #CBD5E1;
        border: 1px solid rgba(148,163,184,0.15);
        border-radius: 7px;
        font-size: 11px;
        font-weight: 780;
    }

    QPushButton#iconToolButton:hover {
        color: #FFFFFF;
        background: rgba(10,132,255,0.20);
        border: 1px solid rgba(10,132,255,0.45);
    }

    QFrame#editorSidePanel {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(17,24,39,0.88), stop:1 rgba(4,9,16,0.96));
        border: 1px solid rgba(148,163,184,0.15);
        border-radius: 7px;
    }

    QLabel#panelTitle {
        color: #F8FAFC;
        background: transparent;
        font-size: 15px;
        font-weight: 900;
        letter-spacing: 0.4px;
    }

    QLabel#composerPanelTitle {
        color: #1892FF;
        background: transparent;
        font-size: 17px;
        font-weight: 920;
        letter-spacing: 0px;
    }

    QLabel#panelText {
        color: #B7C2D0;
        background: transparent;
        font-size: 12px;
        font-weight: 620;
    }

    QLineEdit#librarySearchField,
    QLineEdit#inspectorField,
    QLineEdit {
        background: rgba(7,10,16,0.92);
        color: #F8FAFC;
        border: 1px solid rgba(148,163,184,0.15);
        border-radius: 7px;
        min-height: 38px;
        padding: 0 12px;
        font-size: 12px;
        font-weight: 620;
    }

    QLineEdit#librarySearchField:focus,
    QLineEdit#inspectorField:focus,
    QLineEdit:focus {
        border: 1px solid rgba(10,132,255,0.62);
        background: rgba(2,6,23,0.98);
    }

    QTreeWidget#libraryTree {
        background: transparent;
        color: #F8FAFC;
        border: none;
        outline: none;
        padding: 4px 2px;
        font-size: 12px;
        font-weight: 720;
        selection-background-color: rgba(10,132,255,0.32);
        selection-color: #FFFFFF;
    }

    QTreeWidget#libraryTree::item {
        min-height: 30px;
        padding: 4px 8px;
        border-radius: 7px;
        color: #E5EAF2;
    }

    QTreeWidget#libraryTree::item:hover {
        background: rgba(148,163,184,0.09);
        color: #FFFFFF;
    }

    QTreeWidget#libraryTree::item:selected {
        background: rgba(10,78,181,0.82);
        border: 1px solid rgba(59,130,246,0.54);
        color: #FFFFFF;
    }

    QFrame#canvasArea {
        background: rgba(17,24,39,0.50);
        border: 1px solid rgba(148,163,184,0.12);
        border-radius: 7px;
    }

    QFrame#previewToolbar {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(7,11,18,0.94), stop:1 rgba(13,19,30,0.92));
        border: 1px solid rgba(148,163,184,0.13);
        border-radius: 7px;
    }

    QComboBox#previewToolbarCombo,
    QComboBox#inspectorCombo {
        background: rgba(7,10,16,0.94);
        color: #F8FAFC;
        border: 1px solid rgba(148,163,184,0.16);
        border-radius: 7px;
        min-height: 34px;
        padding: 0 10px;
        font-size: 12px;
        font-weight: 680;
    }

    QComboBox#previewToolbarCombo:hover,
    QComboBox#inspectorCombo:hover {
        border: 1px solid rgba(10,132,255,0.58);
        background: rgba(12,18,29,0.98);
    }

    QComboBox#previewToolbarCombo::drop-down,
    QComboBox#inspectorCombo::drop-down {
        border: none;
        width: 22px;
    }

    QPushButton#previewNavButton {
        min-width: 34px;
        max-width: 34px;
        min-height: 34px;
        background: rgba(24,31,42,0.88);
        color: #E5EAF2;
        border: 1px solid rgba(148,163,184,0.18);
        border-radius: 17px;
        font-size: 17px;
        font-weight: 900;
        padding: 0px;
    }

    QPushButton#previewNavButton:hover {
        background: rgba(10,132,255,0.24);
        border: 1px solid rgba(10,132,255,0.55);
        color: #FFFFFF;
    }

    QLabel#toolbarTinyLabel {
        color: #AAB6C7;
        background: transparent;
        font-size: 10px;
        font-weight: 900;
        letter-spacing: 1px;
    }

    QLabel#canvasBadge {
        background: rgba(8,13,22,0.92);
        color: #F8FAFC;
        border: 1px solid rgba(148,163,184,0.18);
        border-radius: 7px;
        padding: 7px 11px;
        font-size: 12px;
        font-weight: 800;
    }

    QScrollArea#canvasScrollArea,
    QWidget#canvasContent {
        background: qradialgradient(cx:0.5, cy:0.14, radius:0.86, stop:0 rgba(248,250,252,0.19), stop:0.48 rgba(30,41,59,0.42), stop:1 rgba(2,6,23,0.86));
        border: none;
    }

    QFrame#pdfPreviewPage {
        background: #F8FAFC;
        border: 1px solid rgba(255,255,255,0.72);
        border-radius: 8px;
    }

    QLabel#pdfPreviewImage {
        background: #FFFFFF;
        border: none;
        border-radius: 5px;
    }

    QFrame#inspectorSection,
    QFrame#composerSection {
        background: rgba(7,10,16,0.62);
        border: 1px solid rgba(148,163,184,0.13);
        border-radius: 7px;
        margin-top: 6px;
    }

    QWidget#inspectorSectionContent {
        background: transparent;
        border: none;
    }

    QPushButton#sectionToggleButton {
        background: transparent;
        color: #F8FAFC;
        border: none;
        border-radius: 7px;
        min-height: 36px;
        padding: 0 11px;
        text-align: left;
        font-size: 12px;
        font-weight: 840;
    }

    QPushButton#sectionToggleButton:hover {
        background: rgba(10,132,255,0.13);
    }

    QFrame#composerTopNav {
        background: rgba(4,9,16,0.62);
        border: 1px solid rgba(10,132,255,0.24);
        border-radius: 8px;
        padding: 8px;
    }

    QPushButton#composerTopNavButton {
        background: rgba(8,38,82,0.54);
        color: #F8FAFC;
        border: 1px solid rgba(10,132,255,0.38);
        border-radius: 7px;
        min-height: 38px;
        padding: 0px 10px;
        font-size: 11px;
        font-weight: 850;
    }

    QPushButton#composerTopNavButton:checked {
        background: rgba(10,132,255,0.32);
        border: 1px solid rgba(96,165,250,0.72);
    }

    QFrame#composerMiniCard,
    QFrame#composerMiniCardAccent {
        background: rgba(7,10,16,0.66);
        border: 1px solid rgba(148,163,184,0.12);
        border-radius: 7px;
    }

    QFrame#composerMiniCardAccent {
        border: 1px solid rgba(10,132,255,0.38);
        background: rgba(10,132,255,0.08);
    }

    QLabel#composerMiniTitle,
    QLabel#assetStatusTitle,
    QLabel#fieldLabel {
        background: transparent;
        border: none;
        color: #46A6FF;
        font-size: 10px;
        font-weight: 860;
        letter-spacing: 0.2px;
        padding: 0px;
        margin: 0px;
    }

    QLabel#composerMiniValue,
    QLabel#assetStatusValue {
        background: transparent;
        border: none;
        color: #F8FAFC;
        font-size: 12px;
        font-weight: 760;
    }

    QLabel#vehiclePreviewBox {
        border: 1px solid rgba(148,163,184,0.22);
        border-radius: 7px;
        padding: 10px;
        background: rgba(248,250,252,0.96);
        color: #475569;
        font-size: 11px;
        font-weight: 760;
    }

    QFrame#composerFooter {
        background: rgba(4,9,16,0.88);
        border-top: 1px solid rgba(148,163,184,0.13);
    }

    /* Fase 7.2 - Desktop Premium refinement */
    QFrame#editorTopBar {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #050912, stop:0.46 #090E17, stop:1 #05070D);
        border-bottom: 1px solid rgba(148,163,184,0.18);
        min-height: 76px;
        max-height: 84px;
    }

    QFrame#editorBrandBlock {
        background: transparent;
        border: none;
        min-width: 104px;
        max-width: 124px;
    }

    QLabel#editorBrand {
        color: #F8FAFC;
        font-size: 17px;
        font-weight: 820;
        letter-spacing: 2px;
        background: transparent;
    }

    QFrame#editorTopGroup {
        background: rgba(13,19,30,0.78);
        border: 1px solid rgba(148,163,184,0.14);
        border-radius: 7px;
    }

    QLabel#editorTopGroupLabel {
        color: rgba(203,213,225,0.72);
        font-size: 9px;
        font-weight: 820;
        letter-spacing: 1px;
    }

    QPushButton#topNavButton {
        background: transparent;
        color: #F8FAFC;
        border: 1px solid transparent;
        border-radius: 7px;
        min-height: 34px;
        padding: 0px 10px;
        font-size: 12px;
        font-weight: 800;
    }

    QPushButton#topNavButton:hover {
        background: rgba(30,64,175,0.30);
        border: 1px solid rgba(96,165,250,0.44);
        color: #FFFFFF;
    }

    QPushButton#topNavButton:pressed,
    QPushButton#topNavButton[active="true"] {
        background: rgba(10,132,255,0.25);
        border: 1px solid rgba(96,165,250,0.66);
        color: #FFFFFF;
    }

    QPushButton#primaryButton,
    QPushButton#secondaryButton,
    QPushButton#ghostButton,
    QPushButton#iconToolButton,
    QPushButton#previewNavButton,
    QPushButton#composerTopNavButton {
        outline: none;
    }

    QPushButton#primaryButton {
        min-height: 38px;
        padding: 0px 16px;
        border-radius: 7px;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1478F2, stop:1 #0753AE);
        border: 1px solid rgba(147,197,253,0.76);
        color: #FFFFFF;
        font-size: 12px;
        font-weight: 850;
    }

    QPushButton#primaryButton:hover {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1F8BFF, stop:1 #0B63CE);
        border: 1px solid rgba(191,219,254,0.92);
    }

    QPushButton#primaryButton:pressed {
        background: #0753AE;
        border: 1px solid rgba(96,165,250,0.76);
    }

    QPushButton#secondaryButton,
    QPushButton#ghostButton {
        min-height: 38px;
        padding: 0px 14px;
        border-radius: 7px;
        background: rgba(18,25,38,0.86);
        color: #F8FAFC;
        border: 1px solid rgba(148,163,184,0.16);
        font-size: 12px;
        font-weight: 760;
    }

    QPushButton#secondaryButton:hover,
    QPushButton#ghostButton:hover {
        background: rgba(37,99,235,0.18);
        border: 1px solid rgba(96,165,250,0.42);
    }

    QPushButton#secondaryButton:pressed,
    QPushButton#ghostButton:pressed {
        background: rgba(10,132,255,0.24);
        border: 1px solid rgba(96,165,250,0.56);
    }

    QLineEdit#librarySearchField,
    QLineEdit#inspectorField,
    QLineEdit,
    QComboBox#previewToolbarCombo,
    QComboBox#inspectorCombo {
        min-height: 38px;
        padding: 0px 12px;
        border-radius: 7px;
        background: rgba(5,9,15,0.94);
        color: #F8FAFC;
        border: 1px solid rgba(148,163,184,0.17);
        font-size: 12px;
        font-weight: 650;
        selection-background-color: rgba(10,132,255,0.42);
    }

    QLineEdit#librarySearchField:hover,
    QLineEdit#inspectorField:hover,
    QLineEdit:hover,
    QComboBox#previewToolbarCombo:hover,
    QComboBox#inspectorCombo:hover {
        background: rgba(9,14,23,0.98);
        border: 1px solid rgba(96,165,250,0.38);
    }

    QLineEdit#librarySearchField:focus,
    QLineEdit#inspectorField:focus,
    QLineEdit:focus,
    QComboBox#previewToolbarCombo:focus,
    QComboBox#inspectorCombo:focus {
        background: rgba(4,8,14,0.98);
        border: 1px solid rgba(10,132,255,0.70);
    }

    QFrame#editorSidePanel {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(15,23,42,0.88), stop:1 rgba(4,8,14,0.97));
        border: 1px solid rgba(148,163,184,0.16);
        border-radius: 7px;
    }

    QLabel#panelTitle {
        color: #F8FAFC;
        font-size: 15px;
        font-weight: 900;
        letter-spacing: 0px;
    }

    QLabel#panelText {
        color: #AAB6C7;
        font-size: 12px;
        font-weight: 620;
    }

    QTreeWidget#libraryTree {
        background: rgba(3,7,12,0.34);
        color: #F8FAFC;
        border: 1px solid rgba(148,163,184,0.06);
        border-radius: 7px;
        padding: 6px 4px;
        outline: none;
        font-size: 12px;
        font-weight: 720;
        selection-background-color: rgba(10,132,255,0.36);
        selection-color: #FFFFFF;
    }

    QTreeWidget#libraryTree::item {
        min-height: 31px;
        padding: 4px 9px;
        border-radius: 7px;
        color: #E5EAF2;
    }

    QTreeWidget#libraryTree::item:hover {
        background: rgba(148,163,184,0.10);
        color: #FFFFFF;
    }

    QTreeWidget#libraryTree::item:selected {
        background: rgba(10,78,181,0.86);
        border: 1px solid rgba(96,165,250,0.58);
        color: #FFFFFF;
    }

    QFrame#canvasArea {
        background: rgba(12,18,29,0.62);
        border: 1px solid rgba(148,163,184,0.13);
        border-radius: 7px;
    }

    QFrame#previewToolbar {
        background: rgba(4,8,14,0.78);
        border: 1px solid rgba(148,163,184,0.13);
        border-radius: 7px;
    }

    QPushButton#previewNavButton {
        min-width: 34px;
        max-width: 34px;
        min-height: 34px;
        max-height: 34px;
        background: rgba(19,27,40,0.90);
        color: #E5EAF2;
        border: 1px solid rgba(148,163,184,0.20);
        border-radius: 17px;
        font-size: 17px;
        font-weight: 900;
        padding: 0px;
    }

    QPushButton#previewNavButton:hover {
        background: rgba(10,132,255,0.24);
        border: 1px solid rgba(96,165,250,0.58);
        color: #FFFFFF;
    }

    QLabel#toolbarTinyLabel {
        color: #B6C2D2;
        background: transparent;
        font-size: 11px;
        font-weight: 760;
        letter-spacing: 0px;
    }

    QLabel#canvasBadge {
        background: rgba(7,11,18,0.92);
        color: #F8FAFC;
        border: 1px solid rgba(148,163,184,0.18);
        border-radius: 7px;
        padding: 7px 12px;
        font-size: 12px;
        font-weight: 800;
    }

    QScrollArea#canvasScrollArea,
    QWidget#canvasContent {
        background: qradialgradient(cx:0.5, cy:0.12, radius:0.92, stop:0 rgba(248,250,252,0.16), stop:0.42 rgba(30,41,59,0.46), stop:1 rgba(1,4,9,0.93));
        border: none;
    }

    QFrame#pdfPreviewPage {
        background: #F8FAFC;
        border: 1px solid rgba(255,255,255,0.82);
        border-radius: 8px;
    }

    QLabel#pdfPreviewImage {
        background: #FFFFFF;
        border: none;
        border-radius: 5px;
    }

    QFrame#inspectorSection,
    QFrame#composerSection {
        background: rgba(6,10,17,0.70);
        border: 1px solid rgba(148,163,184,0.14);
        border-radius: 7px;
        margin-top: 7px;
    }

    QWidget#inspectorSectionContent {
        background: transparent;
        border: none;
    }

    QPushButton#sectionToggleButton {
        background: transparent;
        color: #F8FAFC;
        border: none;
        border-radius: 7px;
        min-height: 38px;
        padding: 0px 12px;
        text-align: left;
        font-size: 12px;
        font-weight: 860;
    }

    QPushButton#sectionToggleButton:hover {
        background: rgba(10,132,255,0.14);
    }

    QScrollArea {
        background: transparent;
        border: none;
    }

    QScrollBar:vertical {
        background: transparent;
        width: 7px;
        margin: 8px 2px 8px 2px;
        border-radius: 4px;
    }

    QScrollBar::handle:vertical {
        background: rgba(100,116,139,0.52);
        border-radius: 4px;
        min-height: 44px;
    }

    QScrollBar::handle:vertical:hover {
        background: rgba(148,163,184,0.78);
    }

    QScrollBar::add-line:vertical,
    QScrollBar::sub-line:vertical {
        height: 0px;
        background: transparent;
    }

    QScrollBar::add-page:vertical,
    QScrollBar::sub-page:vertical {
        background: transparent;
    }

    QScrollBar:horizontal {
        background: transparent;
        height: 7px;
        margin: 2px 8px 2px 8px;
        border-radius: 4px;
    }

    QScrollBar::handle:horizontal {
        background: rgba(100,116,139,0.52);
        border-radius: 4px;
        min-width: 44px;
    }

    QScrollBar::handle:horizontal:hover {
        background: rgba(148,163,184,0.78);
    }

    QScrollBar::add-line:horizontal,
    QScrollBar::sub-line:horizontal {
        width: 0px;
        background: transparent;
    }

    QScrollBar::add-page:horizontal,
    QScrollBar::sub-page:horizontal {
        background: transparent;
    }

    /* Fase 8 - UX Premium + identidade final */
    QFrame#editorTopBar {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #050912, stop:0.48 #080D15, stop:1 #04060A);
        border-bottom: 1px solid rgba(148,163,184,0.17);
        min-height: 76px;
        max-height: 84px;
    }

    QFrame#editorBrandBlock {
        min-width: 124px;
        max-width: 138px;
        background: transparent;
        border: none;
    }

    QLabel#editorBrandLogo {
        background: transparent;
        border: none;
    }

    QFrame#editorTopGroup,
    QFrame#editorSidePanel,
    QFrame#canvasArea,
    QFrame#previewToolbar,
    QFrame#inspectorSection,
    QFrame#composerSection,
    QFrame#composerMiniCard,
    QFrame#composerMiniCardAccent {
        border-radius: 8px;
    }

    QFrame#editorTopGroup {
        background: rgba(13,19,30,0.76);
        border: 1px solid rgba(148,163,184,0.15);
    }

    QFrame#editorTopGroup:hover {
        background: rgba(16,24,38,0.86);
        border: 1px solid rgba(148,163,184,0.22);
    }

    QPushButton#primaryButton,
    QPushButton#secondaryButton,
    QPushButton#ghostButton,
    QPushButton#iconToolButton,
    QPushButton#topNavButton,
    QPushButton#previewNavButton,
    QPushButton#composerTopNavButton,
    QPushButton#sectionToggleButton {
        border-radius: 8px;
        outline: none;
    }

    QPushButton#primaryButton {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1785FF, stop:1 #0759BE);
        border: 1px solid rgba(147,197,253,0.78);
        color: #FFFFFF;
        font-weight: 850;
    }

    QPushButton#primaryButton:hover {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2992FF, stop:1 #0A67D4);
        border: 1px solid rgba(191,219,254,0.94);
    }

    QPushButton#primaryButton:pressed,
    QPushButton#primaryButton[loading="true"] {
        background: #0753AE;
        border: 1px solid rgba(96,165,250,0.72);
        padding-top: 1px;
    }

    QPushButton#primaryButton:disabled,
    QPushButton#secondaryButton:disabled,
    QPushButton#ghostButton:disabled,
    QPushButton#iconToolButton:disabled,
    QPushButton#topNavButton:disabled,
    QPushButton#previewNavButton:disabled,
    QPushButton#composerTopNavButton:disabled {
        background: rgba(15,23,42,0.46);
        border: 1px solid rgba(148,163,184,0.09);
        color: rgba(203,213,225,0.36);
    }

    QPushButton#secondaryButton,
    QPushButton#ghostButton,
    QPushButton#iconToolButton {
        background: rgba(18,25,38,0.84);
        border: 1px solid rgba(148,163,184,0.16);
        color: #F8FAFC;
    }

    QPushButton#secondaryButton:hover,
    QPushButton#ghostButton:hover,
    QPushButton#iconToolButton:hover {
        background: rgba(30,64,175,0.20);
        border: 1px solid rgba(96,165,250,0.44);
        color: #FFFFFF;
    }

    QPushButton#secondaryButton:pressed,
    QPushButton#ghostButton:pressed,
    QPushButton#iconToolButton:pressed {
        background: rgba(10,132,255,0.26);
        border: 1px solid rgba(96,165,250,0.58);
        padding-top: 1px;
    }

    QPushButton#topNavButton {
        background: transparent;
        border: 1px solid transparent;
        color: #F8FAFC;
    }

    QPushButton#topNavButton:hover {
        background: rgba(30,64,175,0.24);
        border: 1px solid rgba(96,165,250,0.40);
    }

    QPushButton#topNavButton:pressed,
    QPushButton#topNavButton[active="true"] {
        background: rgba(10,132,255,0.25);
        border: 1px solid rgba(96,165,250,0.66);
        color: #FFFFFF;
    }

    QPushButton#topNavButton:focus,
    QPushButton#primaryButton:focus,
    QPushButton#secondaryButton:focus,
    QPushButton#ghostButton:focus,
    QPushButton#iconToolButton:focus,
    QPushButton#previewNavButton:focus,
    QPushButton#composerTopNavButton:focus,
    QPushButton#sectionToggleButton:focus {
        border: 1px solid rgba(125,190,255,0.74);
    }

    QLineEdit#librarySearchField,
    QLineEdit#inspectorField,
    QLineEdit,
    QComboBox#previewToolbarCombo,
    QComboBox#inspectorCombo {
        background: rgba(5,9,15,0.95);
        color: #F8FAFC;
        border: 1px solid rgba(148,163,184,0.17);
        border-radius: 8px;
        selection-background-color: rgba(10,132,255,0.46);
        selection-color: #FFFFFF;
        placeholder-text-color: rgba(170,182,199,0.60);
    }

    QLineEdit#librarySearchField:hover,
    QLineEdit#inspectorField:hover,
    QLineEdit:hover,
    QComboBox#previewToolbarCombo:hover,
    QComboBox#inspectorCombo:hover {
        background: rgba(10,15,24,0.98);
        border: 1px solid rgba(96,165,250,0.40);
    }

    QLineEdit#librarySearchField:focus,
    QLineEdit#inspectorField:focus,
    QLineEdit:focus,
    QComboBox#previewToolbarCombo:focus,
    QComboBox#inspectorCombo:focus {
        background: rgba(4,8,14,0.99);
        border: 1px solid rgba(10,132,255,0.76);
    }

    QLineEdit:disabled,
    QComboBox:disabled {
        background: rgba(15,23,42,0.42);
        border: 1px solid rgba(148,163,184,0.08);
        color: rgba(203,213,225,0.38);
    }

    QComboBox QAbstractItemView {
        background: #050912;
        color: #F8FAFC;
        border: 1px solid rgba(96,165,250,0.34);
        border-radius: 8px;
        padding: 6px;
        selection-background-color: rgba(10,132,255,0.78);
        selection-color: #FFFFFF;
        outline: none;
    }

    QCheckBox#inspectorCheck {
        spacing: 9px;
        color: #E5EAF2;
    }

    QCheckBox#inspectorCheck:hover {
        color: #FFFFFF;
    }

    QCheckBox#inspectorCheck::indicator {
        width: 15px;
        height: 15px;
        border-radius: 4px;
        background: rgba(5,9,15,0.95);
        border: 1px solid rgba(148,163,184,0.28);
    }

    QCheckBox#inspectorCheck::indicator:hover {
        border: 1px solid rgba(96,165,250,0.58);
    }

    QCheckBox#inspectorCheck::indicator:checked {
        background: #0A84FF;
        border: 1px solid rgba(191,219,254,0.86);
    }

    QTreeWidget#libraryTree {
        background: rgba(3,7,12,0.38);
        border: 1px solid rgba(148,163,184,0.08);
        border-radius: 8px;
        padding: 6px 4px;
        outline: none;
    }

    QTreeWidget#libraryTree:focus {
        border: 1px solid rgba(10,132,255,0.42);
    }

    QTreeWidget#libraryTree::branch {
        background: transparent;
    }

    QTreeWidget#libraryTree::item {
        min-height: 31px;
        padding: 4px 9px;
        border-radius: 8px;
        color: #E5EAF2;
    }

    QTreeWidget#libraryTree::item:hover {
        background: rgba(148,163,184,0.11);
        color: #FFFFFF;
    }

    QTreeWidget#libraryTree::item:selected {
        background: rgba(10,78,181,0.86);
        border: 1px solid rgba(96,165,250,0.62);
        color: #FFFFFF;
    }

    QFrame#editorSidePanel {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(15,23,42,0.90), stop:1 rgba(3,7,12,0.98));
        border: 1px solid rgba(148,163,184,0.16);
    }

    QFrame#editorSidePanel:hover {
        border: 1px solid rgba(148,163,184,0.21);
    }

    QFrame#inspectorSection,
    QFrame#composerSection,
    QFrame#composerMiniCard,
    QFrame#composerMiniCardAccent {
        background: rgba(6,10,17,0.72);
        border: 1px solid rgba(148,163,184,0.14);
    }

    QFrame#inspectorSection:hover,
    QFrame#composerSection:hover,
    QFrame#composerMiniCard:hover,
    QFrame#composerMiniCardAccent:hover {
        background: rgba(8,13,22,0.84);
        border: 1px solid rgba(148,163,184,0.22);
    }

    QFrame#composerMiniCardAccent {
        background: rgba(10,132,255,0.09);
        border: 1px solid rgba(10,132,255,0.40);
    }

    QPushButton#sectionToggleButton {
        background: transparent;
        color: #F8FAFC;
        border: 1px solid transparent;
        min-height: 38px;
    }

    QPushButton#sectionToggleButton:hover {
        background: rgba(10,132,255,0.13);
        border: 1px solid rgba(96,165,250,0.20);
    }

    QPushButton#sectionToggleButton:pressed {
        background: rgba(10,132,255,0.20);
    }

    QPushButton#composerTopNavButton {
        background: rgba(8,38,82,0.52);
        border: 1px solid rgba(10,132,255,0.34);
        color: #F8FAFC;
    }

    QPushButton#composerTopNavButton:hover {
        background: rgba(10,132,255,0.22);
        border: 1px solid rgba(96,165,250,0.54);
    }

    QPushButton#composerTopNavButton:checked,
    QPushButton#composerTopNavButton:pressed {
        background: rgba(10,132,255,0.34);
        border: 1px solid rgba(147,197,253,0.76);
    }

    QFrame#canvasArea {
        background: rgba(12,18,29,0.66);
        border: 1px solid rgba(148,163,184,0.14);
    }

    QFrame#previewToolbar {
        background: rgba(4,8,14,0.82);
        border: 1px solid rgba(148,163,184,0.14);
    }

    QPushButton#previewNavButton {
        background: rgba(19,27,40,0.92);
        border: 1px solid rgba(148,163,184,0.22);
        color: #E5EAF2;
    }

    QPushButton#previewNavButton:hover {
        background: rgba(10,132,255,0.26);
        border: 1px solid rgba(96,165,250,0.62);
        color: #FFFFFF;
    }

    QPushButton#previewNavButton:pressed {
        background: rgba(10,132,255,0.34);
    }

    QScrollArea#canvasScrollArea,
    QWidget#canvasContent {
        background: qradialgradient(cx:0.5, cy:0.12, radius:0.92, stop:0 rgba(248,250,252,0.17), stop:0.42 rgba(30,41,59,0.47), stop:1 rgba(1,4,9,0.94));
        border: none;
    }

    QFrame#pdfPreviewPage {
        background: #F8FAFC;
        border: 1px solid rgba(255,255,255,0.86);
        border-radius: 9px;
    }

    QLabel#pdfPreviewImage {
        background: #FFFFFF;
        border: none;
        border-radius: 6px;
    }

    QSlider#previewZoomSlider::groove:horizontal {
        height: 5px;
        border-radius: 3px;
        background: rgba(148,163,184,0.26);
    }

    QSlider#previewZoomSlider::sub-page:horizontal {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0A84FF, stop:1 #60A5FA);
        border-radius: 3px;
    }

    QSlider#previewZoomSlider::handle:horizontal {
        width: 16px;
        height: 16px;
        margin: -6px 0px;
        border-radius: 8px;
        background: #F8FAFC;
        border: 2px solid #0A84FF;
    }

    QSlider#previewZoomSlider::handle:horizontal:hover {
        background: #FFFFFF;
        border: 2px solid #60A5FA;
    }

    QScrollBar:vertical {
        background: transparent;
        width: 8px;
        margin: 8px 2px 8px 2px;
        border-radius: 4px;
    }

    QScrollBar::handle:vertical {
        background: rgba(100,116,139,0.46);
        border-radius: 4px;
        min-height: 46px;
    }

    QScrollBar::handle:vertical:hover {
        background: rgba(148,163,184,0.76);
    }

    QScrollBar::handle:vertical:pressed {
        background: rgba(10,132,255,0.70);
    }

    QScrollBar:horizontal {
        background: transparent;
        height: 8px;
        margin: 2px 8px 2px 8px;
        border-radius: 4px;
    }

    QScrollBar::handle:horizontal {
        background: rgba(100,116,139,0.46);
        border-radius: 4px;
        min-width: 46px;
    }

    QScrollBar::handle:horizontal:hover {
        background: rgba(148,163,184,0.76);
    }

    QScrollBar::handle:horizontal:pressed {
        background: rgba(10,132,255,0.70);
    }

    QMenu::item:selected {
        background: rgba(10,132,255,0.72);
        color: #FFFFFF;
    }

'''


def apply_axion_theme(app: QApplication) -> None:
    families = set(QFontDatabase.families())
    if "Inter" in families:
        app.setFont(QFont("Inter", 10))
    else:
        for font_path in (
            Path("C:/Windows/Fonts/segoeui.ttf"),
            Path("C:/Windows/Fonts/arial.ttf"),
        ):
            if font_path.exists():
                QFontDatabase.addApplicationFont(str(font_path))
        app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(AXION_QSS)


def light_axion_qss() -> str:
    # Tema claro técnico com substituição segura.
    qss = AXION_QSS
    replacements = {
        "#000000": "@@BG@@",
        "#080808": "@@SURFACE@@",
        "#111111": "@@SURFACE_2@@",
        "#F5F5F5": "@@TEXT@@",
        "#A1A1AA": "@@MUTED@@",
    }
    for old, token in replacements.items():
        qss = qss.replace(old, token)
    final = {
        "@@BG@@": "#F5F5F5",
        "@@SURFACE@@": "#FFFFFF",
        "@@SURFACE_2@@": "#E5E7EB",
        "@@TEXT@@": "#000000",
        "@@MUTED@@": "#4B5563",
    }
    for token, color in final.items():
        qss = qss.replace(token, color)
    qss += """
        QDialog, QDialog QWidget { background: #F5F5F5; color: #000000; }
        QPushButton#primaryButton { background: #0A84FF; color: #FFFFFF; }
        QPushButton#secondaryButton, QPushButton#recentProjectButton { background: #FFFFFF; color: #000000; border: 1px solid #CBD5E1; }
        QPushButton#dangerButton { background: #FFF1F2; color: #991B1B; border: 1px solid #FCA5A5; }
        QLineEdit, QComboBox { background: #FFFFFF; color: #000000; border: 1px solid #CBD5E1; }
    """
    return qss
