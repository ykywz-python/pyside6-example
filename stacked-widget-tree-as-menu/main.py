import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QTreeWidget, QTreeWidgetItem, QLabel, QStackedWidget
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
        self.setStyleSheet("background-color: lightgreen; border: 1px solid gray;")

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Tree Widget Demo")
        self.setGeometry(100, 100, 700, 500)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        # 1. QTreeWidget Setup
        self.tree_widget = QTreeWidget()
        self.tree_widget.setHeaderLabels(["Categories"])
        self.tree_widget.setFixedWidth(200)
        
        # Data structure for tree items and their corresponding content
        self.tree_data = {
            "Group A": {
                "Child A1": "Content for Child A1: Detail 1.",
                "Child A2": "Content for Child A2: Detail 2."
            },
            "Group B": {
                "Child B1": "Content for Child B1: Detail 3.",
                "Child B2": "Content for Child B2: Detail 4."
            },
            "Stand Alone Item": "Content for Stand Alone Item: No children."
        }
        
        self.all_item_names = [] # To keep track of item names in order
        
        # 2. QStackedWidget Setup
        self.stacked_widget = QStackedWidget()
        self.item_to_index_map = {} # Maps item name to the index in QStackedWidget
        
        # Populate the tree and the stacked widget simultaneously
        self.populate_tree(self.tree_data, self.tree_widget.invisibleRootItem())

        # 3. Connection
        # Connect the itemPressed signal (QTreeWidgetItem) to the slot
        self.tree_widget.itemPressed.connect(self.show_other_widget)

        # Layout arrangement
        main_layout.addWidget(self.tree_widget)
        main_layout.addWidget(self.stacked_widget)
        
        # Select the first item by default and show its content
        if self.tree_widget.topLevelItem(0):
            self.tree_widget.setCurrentItem(self.tree_widget.topLevelItem(0))
            self.show_other_widget(self.tree_widget.currentItem(), 0) # Pass dummy column index

    def populate_tree(self, data, parent_item):
        """Recursively populates the QTreeWidget and QStackedWidget."""
        for name, value in data.items():
            tree_item = QTreeWidgetItem(parent_item)
            tree_item.setText(0, name)
            
            # Determine content and widget creation
            if isinstance(value, dict):
                # This is a parent/group item, recurse
                self.populate_tree(value, tree_item)
                # You might create a generic 'group' widget here, 
                # but for simplicity, we'll just skip adding parents to the stack
                # unless they have explicit content defined in a real application.
                # Here, we'll use the item name as its content for groups.
                content = f"Selected Group: {name}. Expand to see children."
            else:
                # This is a leaf/child item with specific content
                content = value
                
            # Create the content widget and add it to the stack
            widget = OtherWidget(content)
            stack_index = self.stacked_widget.addWidget(widget)
            
            # Store the mapping: item name -> stack index
            # Using data(0, Qt.UserRole) is better for storing data than using the text, 
            # but using the text is fine for a small example.
            self.item_to_index_map[name] = stack_index
            
    def show_other_widget(self, item, column):
        """
        Slot method triggered when a QTreeWidgetItem is pressed.
        Switches the visible widget in the QStackedWidget.
        """
        item_text = item.text(0) # Get the text from the first column
        
        if item_text in self.item_to_index_map:
            stack_index = self.item_to_index_map[item_text]
            self.stacked_widget.setCurrentIndex(stack_index)
        else:
            # Fallback if a group item was pressed but wasn't added to the map 
            # (only happens if the logic in populate_tree changes)
            print(f"Content not found for item: {item_text}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())