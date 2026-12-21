
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QMessageBox,
    QComboBox,
    QCheckBox,
    QSpinBox,
    QScrollArea,
)

from PySide6.QtCore import Qt, QSettings

from app.core.settings import get_bool_setting


class BetaAccessSettings(QWidget):

    def __init__(self, api, theme="Dark", theme_callback=None):
        super().__init__()

        self.api = api
        self.theme_callback = theme_callback
        self.settings_store = QSettings("SpeedBench", "SpeedBench")

        self.dark_stylesheet = """
            QFrame#Panel {
                background-color: #191C23;
                border: 1px solid #292D36;
                border-radius: 10px;
            }

            QLabel#Title {
                font-size: 27px;
                font-weight: bold;
                color: #FFFFFF;
            }

            QLabel#Muted {
                color: #9299A8;
            }

            QLineEdit {
                background-color: #0C0E12;
                border: 1px solid #343A48;
                border-radius: 6px;
                padding: 12px;
                color: white;
            }

            QPushButton {
                background-color: #242832;
                border: none;
                border-radius: 7px;
                padding: 12px;
            }

            QPushButton:hover {
                background-color: #343A48;
            }

            QPushButton#SaveButton {
                background-color: #315BEA;
                color: white;
                font-weight: bold;
            }

            QPushButton#RemoveButton {
                background-color: #713B42;
                color: white;
            }
        """
        self.setStyleSheet(self.dark_stylesheet)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        content = QWidget()
        main_layout = QVBoxLayout(content)

        main_layout.setContentsMargins(35, 30, 35, 30)
        main_layout.setSpacing(20)

        title = QLabel("Settings")
        title.setObjectName("Title")

        subtitle = QLabel(
            "Manage your SpeedBench private beta access."
        )
        subtitle.setObjectName("Muted")

        main_layout.addWidget(title)
        main_layout.addWidget(subtitle)

        appearance_panel = QFrame()
        appearance_panel.setObjectName("Panel")

        appearance_layout = QVBoxLayout(appearance_panel)
        appearance_layout.setContentsMargins(22, 22, 22, 22)
        appearance_layout.setSpacing(12)

        appearance_heading = QLabel("APPEARANCE")
        appearance_heading.setObjectName("Muted")

        appearance_description = QLabel(
            "Choose the SpeedBench interface theme."
        )
        appearance_description.setWordWrap(True)

        theme_layout = QHBoxLayout()
        theme_layout.addWidget(QLabel("Theme:"))

        self.theme_selector = QComboBox()
        self.theme_selector.addItem("Dark")
        self.theme_selector.addItem("Light")
        self.theme_selector.addItem("Midnight")
        self.theme_selector.addItem("Ocean")
        self.theme_selector.addItem("Forest")
        self.theme_selector.addItem("Sunset")
        self.theme_selector.addItem("Dracula")
        self.theme_selector.addItem("Nord")
        self.theme_selector.addItem("Rose")
        self.theme_selector.addItem("Solarized")
        self.theme_selector.addItem("Terminal")
        self.theme_selector.setFixedWidth(180)
        self.theme_selector.setCurrentText(theme)
        self.theme_selector.currentTextChanged.connect(
            self.change_theme
        )

        theme_layout.addWidget(self.theme_selector)
        theme_layout.addStretch()

        appearance_layout.addWidget(appearance_heading)
        appearance_layout.addWidget(appearance_description)
        appearance_layout.addLayout(theme_layout)

        main_layout.addWidget(appearance_panel)

        accessibility_panel = QFrame()
        accessibility_panel.setObjectName("Panel")
        accessibility_layout = QVBoxLayout(accessibility_panel)
        accessibility_layout.setContentsMargins(22, 22, 22, 22)
        accessibility_layout.setSpacing(10)

        accessibility_heading = QLabel("ACCESSIBILITY")
        accessibility_heading.setObjectName("Muted")
        accessibility_layout.addWidget(accessibility_heading)

        self.large_text_checkbox = QCheckBox("Use large interface text")
        self.large_text_checkbox.setChecked(
            get_bool_setting(
                self.settings_store,
                "accessibility/large_text"
            )
        )
        self.large_text_checkbox.toggled.connect(
            self.save_accessibility_settings
        )

        self.high_contrast_checkbox = QCheckBox("Use high-contrast colors")
        self.high_contrast_checkbox.setChecked(
            get_bool_setting(
                self.settings_store,
                "accessibility/high_contrast"
            )
        )
        self.high_contrast_checkbox.toggled.connect(
            self.save_accessibility_settings
        )

        self.reduce_motion_checkbox = QCheckBox("Reduce visualizer motion")
        self.reduce_motion_checkbox.setToolTip(
            "Limits playback to at most two visualizer steps per second."
        )
        self.reduce_motion_checkbox.setChecked(
            get_bool_setting(
                self.settings_store,
                "accessibility/reduce_motion"
            )
        )
        self.reduce_motion_checkbox.toggled.connect(
            self.save_accessibility_settings
        )

        accessibility_layout.addWidget(self.large_text_checkbox)
        accessibility_layout.addWidget(self.high_contrast_checkbox)
        accessibility_layout.addWidget(self.reduce_motion_checkbox)
        main_layout.addWidget(accessibility_panel)

        alerts_panel = QFrame()
        alerts_panel.setObjectName("Panel")
        alerts_layout = QVBoxLayout(alerts_panel)
        alerts_layout.setContentsMargins(22, 22, 22, 22)
        alerts_layout.setSpacing(10)

        alerts_heading = QLabel("REGRESSION ALERTS")
        alerts_heading.setObjectName("Muted")
        alerts_layout.addWidget(alerts_heading)

        self.regression_checkbox = QCheckBox(
            "Alert when benchmark results regress"
        )
        self.regression_checkbox.setChecked(
            get_bool_setting(
                self.settings_store,
                "alerts/regression_enabled",
                True
            )
        )

        threshold_layout = QHBoxLayout()
        threshold_layout.addWidget(QLabel("Regression threshold:"))
        self.regression_threshold = QSpinBox()
        self.regression_threshold.setRange(1, 100)
        self.regression_threshold.setSuffix("%")
        self.regression_threshold.setValue(
            int(self.settings_store.value("alerts/regression_percent", 10))
        )
        threshold_layout.addWidget(self.regression_threshold)
        threshold_layout.addStretch()

        self.regression_checkbox.toggled.connect(
            self.save_alert_settings
        )
        self.regression_threshold.valueChanged.connect(
            self.save_alert_settings
        )

        alerts_layout.addWidget(self.regression_checkbox)
        alerts_layout.addLayout(threshold_layout)
        main_layout.addWidget(alerts_panel)

        tray_panel = QFrame()
        tray_panel.setObjectName("Panel")
        tray_layout = QVBoxLayout(tray_panel)
        tray_layout.setContentsMargins(22, 22, 22, 22)
        tray_layout.setSpacing(10)

        tray_heading = QLabel("SYSTEM TRAY")
        tray_heading.setObjectName("Muted")
        tray_layout.addWidget(tray_heading)

        self.close_to_tray_checkbox = QCheckBox(
            "Keep SpeedBench running in the system tray when closed"
        )
        self.close_to_tray_checkbox.setChecked(
            get_bool_setting(
                self.settings_store,
                "tray/close_to_tray"
            )
        )
        self.close_to_tray_checkbox.toggled.connect(
            self.save_tray_settings
        )

        tray_layout.addWidget(self.close_to_tray_checkbox)
        main_layout.addWidget(tray_panel)

        # Beta access panel

        panel = QFrame()
        panel.setObjectName("Panel")

        panel_layout = QVBoxLayout(panel)

        panel_layout.setContentsMargins(22, 22, 22, 22)
        panel_layout.setSpacing(15)

        heading = QLabel("PRIVATE BETA ACCESS")
        heading.setObjectName("Muted")

        description = QLabel(
            "Enter your private beta access key to enable "
            "online benchmark submissions."
        )
        description.setWordWrap(True)

        self.token_input = QLineEdit()
        self.token_input.setPlaceholderText(
            "Enter your beta access key"
        )

        self.token_input.setEchoMode(
            QLineEdit.EchoMode.Password
        )

        self.status_label = QLabel()
        self.status_label.setObjectName("Muted")

        # Buttons

        button_layout = QHBoxLayout()

        self.save_button = QPushButton("Save Access Key")
        self.save_button.setObjectName("SaveButton")

        self.remove_button = QPushButton("Remove Access Key")
        self.remove_button.setObjectName("RemoveButton")

        self.save_button.clicked.connect(
            self.save_token
        )

        self.remove_button.clicked.connect(
            self.remove_token
        )

        button_layout.addWidget(self.save_button)
        button_layout.addWidget(self.remove_button)

        panel_layout.addWidget(heading)
        panel_layout.addWidget(description)
        panel_layout.addWidget(self.token_input)
        panel_layout.addLayout(button_layout)
        panel_layout.addWidget(self.status_label)

        main_layout.addWidget(panel)
        main_layout.addStretch()

        scroll_area.setWidget(content)
        root_layout.addWidget(scroll_area)

        self.refresh_status()
        self.apply_theme(theme)

    def save_accessibility_settings(self):

        self.settings_store.setValue(
            "accessibility/large_text",
            self.large_text_checkbox.isChecked()
        )
        self.settings_store.setValue(
            "accessibility/high_contrast",
            self.high_contrast_checkbox.isChecked()
        )
        self.settings_store.setValue(
            "accessibility/reduce_motion",
            self.reduce_motion_checkbox.isChecked()
        )
        if self.theme_callback is not None:
            self.theme_callback(self.theme_selector.currentText())

    def save_alert_settings(self):

        self.settings_store.setValue(
            "alerts/regression_enabled",
            self.regression_checkbox.isChecked()
        )
        self.settings_store.setValue(
            "alerts/regression_percent",
            self.regression_threshold.value()
        )

    def save_tray_settings(self):

        self.settings_store.setValue(
            "tray/close_to_tray",
            self.close_to_tray_checkbox.isChecked()
        )

    def change_theme(self, theme):

        if self.theme_callback is not None:
            self.theme_callback(theme)

    def apply_theme(self, theme, palette=None):

        if hasattr(self, "theme_selector"):
            normalized_theme = theme if theme in (
                "Dark", "Light", "Midnight", "Ocean", "Forest", "Sunset",
                "Dracula", "Nord", "Rose", "Solarized", "Terminal"
            ) else "Dark"
            if self.theme_selector.currentText() != normalized_theme:
                self.theme_selector.setCurrentText(normalized_theme)

        palettes = {
            "Dark": ("#191C23", "#292D36", "#FFFFFF", "#9299A8",
                     "#242832", "#343A48", "#315BEA", "#0C0E12"),
            "Light": ("#FFFFFF", "#DDE2EA", "#171A21", "#697386",
                      "#FFFFFF", "#DDE3EE", "#315BEA", "#FFFFFF"),
            "Midnight": ("#15182E", "#292E50", "#FFFFFF", "#A6ABD0",
                         "#20243D", "#30365C", "#7C6CF2", "#090B18"),
            "Ocean": ("#102831", "#1D4652", "#F3FFFD", "#9BC3C3",
                      "#173842", "#235460", "#18A999", "#07151A"),
            "Forest": ("#172920", "#294A35", "#F5FFF7", "#A2BAA8",
                       "#20382A", "#315740", "#4BA36A", "#0D1711"),
            "Sunset": ("#2D1A27", "#563548", "#FFF7F9", "#CFAABC",
                       "#412737", "#654052", "#C45B73", "#1A1118"),
            "Dracula": ("#282A36", "#44475A", "#F8F8F2", "#C6C8D1",
                        "#343746", "#44475A", "#BD93F9", "#191A21"),
            "Nord": ("#3B4252", "#4C566A", "#ECEFF4", "#D8DEE9",
                     "#434C5E", "#4C566A", "#88C0D0", "#2E3440"),
            "Rose": ("#32202C", "#59384D", "#FFF7FA", "#D3AFC1",
                     "#432A3A", "#67415A", "#E879A9", "#1A1017"),
            "Solarized": ("#EEE8D5", "#D6CEBA", "#002B36", "#586E75",
                          "#FDF6E3", "#E3DCC9", "#268BD2", "#FDF6E3"),
            "Terminal": ("#080D08", "#275C2B", "#8AFF8A", "#80C980",
                         "#101810", "#18351B", "#008F11", "#000000"),
        }
        if theme not in palettes:
            theme = "Dark"
        panel, border, title, muted, input_bg, hover, accent, code = palettes[theme]
        if palette is not None:
            panel = palette["panel"]
            border = palette["border"]
            title = palette["title"]
            muted = palette["muted"]
            input_bg = palette["input"]
            hover = palette["hover"]
            accent = palette["accent"]
            code = palette["code"]
        text = palette["text"] if palette is not None else title

        self.setStyleSheet(f"""
            QFrame#Panel {{
                background-color: {panel};
                border: 1px solid {border};
                border-radius: 10px;
            }}
            QLabel#Title {{
                font-size: 27px;
                font-weight: bold;
                color: {title};
            }}
            QLabel#Muted {{ color: {muted}; }}
            QLineEdit {{
                background-color: {code};
                border: 1px solid {border};
                border-radius: 6px;
                padding: 12px;
                color: {text};
            }}
            QComboBox {{
                background-color: {input_bg};
                border: 1px solid {border};
                border-radius: 6px;
                padding: 9px;
                color: {text};
            }}
            QComboBox QAbstractItemView {{
                background-color: {input_bg};
                selection-background-color: {accent};
                color: {text};
            }}
            QPushButton {{
                background-color: {input_bg};
                border: none;
                border-radius: 7px;
                padding: 12px;
            }}
            QPushButton:hover {{ background-color: {hover}; }}
            QPushButton#SaveButton {{
                background-color: {accent};
                color: white;
                font-weight: bold;
            }}
            QPushButton#RemoveButton {{
                background-color: #713B42;
                color: white;
            }}
        """)

    # =============================================
    # SAVE ACCESS KEY
    # =============================================

    def save_token(self):

        token = self.token_input.text().strip()

        if not token:

            QMessageBox.warning(
                self,
                "Missing Access Key",
                "Please enter your beta access key."
            )

            return

        try:

            self.api.save_beta_token(token)

            self.token_input.clear()

            self.refresh_status()

            QMessageBox.information(
                self,
                "Access Key Saved",
                "Your beta access key has been securely "
                "saved to Windows Credential Manager."
            )

        except Exception as error:

            QMessageBox.critical(
                self,
                "Save Failed",
                str(error)
            )

    # =============================================
    # REMOVE ACCESS KEY
    # =============================================

    def remove_token(self):

        if not self.api.has_beta_token():

            QMessageBox.information(
                self,
                "No Access Key",
                "There is no active beta access key to remove."
            )

            return

        confirmation = QMessageBox.question(
            self,
            "Remove Beta Access",
            "Are you sure you want to remove your saved "
            "beta access key?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No
        )

        if confirmation != QMessageBox.StandardButton.Yes:
            return

        try:

            self.api.clear_beta_token()

            self.token_input.clear()

            self.refresh_status()

            QMessageBox.information(
                self,
                "Access Key Removed",
                "Your saved beta access key has been removed."
            )

        except Exception as error:

            QMessageBox.critical(
                self,
                "Removal Failed",
                str(error)
            )

    # =============================================
    # UPDATE STATUS
    # =============================================

    def refresh_status(self):

        if self.api.has_beta_token():

            self.status_label.setText(
                "Access key status: Configured"
            )

            self.status_label.setStyleSheet(
                "color: #45C48A; font-weight: bold;"
            )

        else:

            self.status_label.setText(
                "Access key status: Not configured"
            )

            self.status_label.setStyleSheet(
                "color: #E0A04B; font-weight: bold;"
            )
