
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QMessageBox,
)

from PySide6.QtCore import Qt


class BetaAccessSettings(QWidget):

    def __init__(self, api):
        super().__init__()

        self.api = api

        self.setStyleSheet("""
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
        """)

        main_layout = QVBoxLayout(self)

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

        self.refresh_status()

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
