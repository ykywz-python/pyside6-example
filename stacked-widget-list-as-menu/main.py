import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QListWidget, QLabel, QStackedWidget
)
from PySide6.QtCore import Qt

class OtherWidget(QWidget):
    """A simple custom widget to display content."""
    def __init__(self, content):
        super().__init__()
        layout = QVBoxLayout(self)
        label = QLabel(content)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)
        self.setStyleSheet("background-color: lightblue;")

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("List Widget Demo")
        self.setGeometry(100, 100, 600, 400)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        # 1. QListWidget Setup
        self.list_widget = QListWidget()
        self.list_widget.setFixedWidth(150)
        
        # Items and their corresponding content
        self.items_content = {
            "Item A": "Content for Item A: This is a Blue Widget.",
            "Item B": "Content for Item B: This is a Green Widget.",
            "Item C": "Content for Item C: This is a Red Widget."
        }
        
        # Populate the list widget
        for item_name in self.items_content.keys():
            self.list_widget.addItem(item_name)

        # 2. QStackedWidget Setup (for showing different content)
        self.stacked_widget = QStackedWidget()

        # Add "Other Widgets" to the stacked widget
        self.other_widgets = {}
        for name, content in self.items_content.items():
            widget = OtherWidget(content)
            self.other_widgets[name] = widget
            self.stacked_widget.addWidget(widget)

        # 3. Connection
        # Connect the itemPressed signal to the slot method
        self.list_widget.itemPressed.connect(self.show_other_widget)

        # Layout arrangement
        main_layout.addWidget(self.list_widget)
        main_layout.addWidget(self.stacked_widget)
        
        # Select the first item by default and show its content
        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)
            self.show_other_widget(self.list_widget.currentItem())

    def show_other_widget(self, item):
        """
        Slot method triggered when a QListWidgetItem is pressed.
        Switches the visible widget in the QStackedWidget.
        """
        item_text = item.text()
        
        # Find the index of the corresponding widget in the stacked widget
        for i in range(self.stacked_widget.count()):
            widget = self.stacked_widget.widget(i)
            # Assuming the order of adding to the QStackedWidget is the same
            # as iterating over self.items_content. If not, you need a more robust lookup.
            if widget.findChild(QLabel).text().startswith(f"Content for {item_text}"):
                self.stacked_widget.setCurrentIndex(i)
                break


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())