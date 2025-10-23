import sys
import math
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, 
    QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit, QSizePolicy, QStatusBar
)
from PySide6.QtGui import QPixmap, QPainter, QColor, QPen, QClipboard
from PySide6.QtCore import Qt, QRect, QPoint, QSize, QMargins

# --- 1. Custom Widget for Image and Cropping/Selection ---

class CropAreaWidget(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # Set Size Policy to ensure layout respects the image size
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        
        self.setCursor(Qt.CrossCursor)
        self.selection_rect = QRect()
        self.start_point = QPoint()
        self.is_cropping = False
        
        self.original_image_size = QSize() 
        
        # Style sheet to remove default borders/margins
        self.setStyleSheet("QLabel { border: none; padding: 0px; margin: 0px; }")
        self.setFrameStyle(QLabel.NoFrame)

    def set_image(self, file_path):
        pixmap = QPixmap(file_path)
        if pixmap.isNull():
            print("Error loading image.")
            return

        self.original_image_size = pixmap.size()
        
        # Determine maximum size (e.g., 800x600)
        max_size = QSize(800, 600)
        
        scaled_pixmap = pixmap.scaled(
            max_size, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        self.setPixmap(scaled_pixmap)
        
        # CRITICAL FIX: Resize widget to EXACTLY match the scaled pixmap size
        self.resize(scaled_pixmap.size()) 
        self.updateGeometry() 

    # Use event.position().toPoint() for modern PySide6 event handling
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.is_cropping = True
            point = event.position().toPoint()
            self.start_point = point
            self.selection_rect = QRect(self.start_point, point).normalized()
            self.update()

    def mouseMoveEvent(self, event):
        if self.is_cropping:
            end_point = event.position().toPoint()
            self.selection_rect = QRect(self.start_point, end_point).normalized()
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.is_cropping:
            self.is_cropping = False
            end_point = event.position().toPoint()
            self.selection_rect = QRect(self.start_point, end_point).normalized()
            self.update()

    def paintEvent(self, event):
        # Draw the base image
        super().paintEvent(event) 
        
        pixmap = self.pixmap()
        if pixmap is None: return

        # Define drawing boundaries to prevent drawing outside the image
        image_display_rect = QRect(QPoint(0, 0), pixmap.size())

        if not self.selection_rect.isNull():
            painter = QPainter(self)
            
            # Draw a semi-transparent mask outside the selection
            painter.setBrush(QColor(0, 0, 0, 100)) 
            painter.setPen(Qt.NoPen)
            
            # Constrain selection to image bounds
            r = self.selection_rect.intersected(image_display_rect)
            
            # Draw 4 mask areas (Top, Bottom, Left, Right)
            painter.drawRect(image_display_rect.x(), image_display_rect.y(), image_display_rect.width(), r.y())
            painter.drawRect(image_display_rect.x(), r.bottom(), image_display_rect.width(), image_display_rect.height() - r.bottom())
            painter.drawRect(image_display_rect.x(), r.y(), r.x(), r.height())
            painter.drawRect(r.right(), r.y(), image_display_rect.width() - r.right(), r.height())

            # Draw the selection border (Green Box)
            pen = QPen(Qt.green, 2, Qt.SolidLine)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(r)

    def get_ffmpeg_regional_blur_filter(self, sigma):
        """
        Generates the FFmpeg -filter_complex string to apply gblur only to the selected region.
        Filter chain: split -> crop -> gblur -> overlay
        """
        rect = self.selection_rect

        if self.pixmap() is None or self.original_image_size.isNull() or rect.isNull() or sigma <= 0:
            return None, "Select an area and set a positive Sigma value."

        # Calculation logic: scale the on-screen coordinates back to original pixel values
        display_size = self.pixmap().size()
        scale_factor_x = self.original_image_size.width() / display_size.width()
        scale_factor_y = self.original_image_size.height() / display_size.height()

        # Width and Height (w:h)
        w_orig = int(rect.width() * scale_factor_x)
        h_orig = int(rect.height() * scale_factor_y)
        
        # Top-Left Coordinates (x:y)
        x_orig = int(rect.x() * scale_factor_x)
        y_orig = int(rect.y() * scale_factor_y)
        
        # IMPORTANT: FFmpeg requires w, h, x, y to be even numbers for some codecs
        # We round down to the nearest even number to prevent issues
        w_orig = math.floor(w_orig / 2) * 2
        h_orig = math.floor(h_orig / 2) * 2
        x_orig = math.floor(x_orig / 2) * 2
        y_orig = math.floor(y_orig / 2) * 2

        if w_orig <= 0 or h_orig <= 0:
             return None, "Selected area is too small after normalization."

        # FFmpeg Filter Complex for Regional Blur:
        # 1. [0:v]split[main][to_blur]: Duplicates the input stream.
        # 2. [to_blur]crop=W:H:X:Y,gblur=sigma=S[blurred_area]: Crops the area of interest, blurs it.
        # 3. [main][blurred_area]overlay=x:y[out]: Overlays the blurred area back onto the main stream.
        
        filter_complex = (
            f'[0:v]split[main][to_blur]; '
            f'[to_blur]crop={w_orig}:{h_orig}:{x_orig}:{y_orig},gblur=sigma={sigma}[blurred_area]; '
            f'[main][blurred_area]overlay={x_orig}:{y_orig}[out]'
        )
        
        # Return the filter string and the output stream name
        return filter_complex, "[out]"


# --- 2. Main Application Window ---

class CropEditorApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("FFmpeg Regional Blur Generator (PySide6)")
        
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.layout = QVBoxLayout(self.central_widget)

        # 1. Crop Area Widget
        self.crop_widget = CropAreaWidget()
        self.layout.addWidget(self.crop_widget)
        
        # --- BLUR INPUT ---
        blur_widget = QWidget()
        blur_layout = QHBoxLayout(blur_widget)
        blur_layout.setContentsMargins(0, 0, 0, 0)
        
        self.sigma_edit = QLineEdit("3.0") # Default value for sigma is increased for better visibility of blur
        self.sigma_edit.setPlaceholderText("Blur Sigma (e.g., 3.0)")
        self.sigma_edit.setMaximumWidth(100)
        
        blur_layout.addWidget(QLabel("Blur Sigma (Strength):"))
        blur_layout.addWidget(self.sigma_edit)
        blur_layout.addStretch() 
        self.layout.addWidget(blur_widget)
        # ------------------

        # 2. Input/Output File Names
        file_widget = QWidget()
        file_layout = QHBoxLayout(file_widget)
        file_layout.setContentsMargins(0, 0, 0, 0)
        
        self.input_file_edit = QLineEdit()
        self.input_file_edit.setText('test.jpg')
        self.input_file_edit.setPlaceholderText("e.g., input.mp4")
        self.output_file_edit = QLineEdit()
        self.output_file_edit.setText('test_blur.jpg')
        self.output_file_edit.setPlaceholderText("e.g., output_blurred.mp4")
        
        file_layout.addWidget(QLabel("Input File:"))
        file_layout.addWidget(self.input_file_edit)
        file_layout.addWidget(QLabel("Output File:"))
        file_layout.addWidget(self.output_file_edit)
        
        self.layout.addWidget(file_widget)

        # 3. Output and Copy Section
        output_widget = QWidget()
        output_layout = QHBoxLayout(output_widget)
        output_layout.setContentsMargins(0, 0, 0, 0)

        self.ffmpeg_output = QLineEdit()
        self.ffmpeg_output.setReadOnly(True)
        self.ffmpeg_output.setText("Select blur region, set sigma, and click 'Get Command'")
        
        self.get_command_button = QPushButton("Get Command")
        self.get_command_button.clicked.connect(self.update_ffmpeg_output)
        
        self.copy_button = QPushButton("Copy Command")
        self.copy_button.clicked.connect(self.copy_ffmpeg_command)

        output_layout.addWidget(QLabel("FFmpeg Command:"))
        output_layout.addWidget(self.ffmpeg_output)
        output_layout.addWidget(self.get_command_button)
        output_layout.addWidget(self.copy_button)
        
        self.layout.addWidget(output_widget)
        
        self.setStatusBar(QStatusBar(self))

        # Load dummy image (using a file placeholder for runnability)
        self.crop_widget.set_image("test.jpg") 
        
        self.resize(self.crop_widget.size().width() + 50, self.crop_widget.size().height() + 150)


    def update_ffmpeg_output(self):
        """
        Updates QLineEdit with the complete FFmpeg command using -filter_complex.
        """
        # 1. Get blur parameter
        try:
            sigma_text = self.sigma_edit.text().strip()
            sigma = float(sigma_text) if sigma_text else 0.0
            if sigma <= 0.0:
                self.statusBar().showMessage("Error: Sigma must be a positive number.", 3000)
                return
        except ValueError:
            self.statusBar().showMessage("Error: Sigma must be a number.", 3000)
            return

        # 2. Get filter complex and output link from widget
        # The output link is required when using -filter_complex
        filter_complex, status_message = self.crop_widget.get_ffmpeg_regional_blur_filter(sigma)
        
        # 3. Get file names
        input_file = self.input_file_edit.text().strip()
        output_file = self.output_file_edit.text().strip()

        # 4. Validation and Command Construction
        if filter_complex is None:
            command = f"FFmpeg: {status_message}"
        elif not input_file or not output_file:
            command = "FFmpeg: Please enter Input and Output file names."
        else:
            # Full command using -filter_complex
            # -map [out] tells FFmpeg to use the final stream from the complex filter chain
            command = (
                f'ffmpeg -i "{input_file}" '
                f'-filter_complex "{filter_complex}" '
                f'-map "{status_message}" "{output_file}"'
            )
            
        self.ffmpeg_output.setText(command)


    def copy_ffmpeg_command(self):
        """Copies the valid FFmpeg command to the system clipboard."""
        command_text = self.ffmpeg_output.text()
        # Check if the command starts with 'ffmpeg -i' to ensure it's valid
        if command_text and command_text.startswith('ffmpeg -i'):
            clipboard = QApplication.clipboard()
            clipboard.setText(command_text)
            self.statusBar().showMessage("FFmpeg command copied to clipboard!", 3000)
        else:
             self.statusBar().showMessage("No valid FFmpeg command to copy.", 3000)

# --- 3. Run the Application ---

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = CropEditorApp()
    window.show()
    sys.exit(app.exec())
