from PyQt5.QtWidgets import (
    QApplication, QLabel, QComboBox, QHBoxLayout, QVBoxLayout,
    QListWidget, QWidget, QPushButton, QFileDialog, QSlider, QSpinBox
)
from PyQt5.QtCore import Qt, QRect
from PyQt5.QtGui import QPixmap, QPainter, QPen
import os
from PIL import Image, ImageEnhance

class CropLabel(QLabel):
    """
    QLabel subclass that handles click-drag crop selection.
    It expects:
      - editor: Editor instance (holds PIL Image, filename, working_directory)
      - photoshop: Photoshop instance (so we can call photoshop.show_image())
    """
    def __init__(self, editor, photoshop, parent=None):
        super().__init__(parent)
        self.editor = editor
        self.photoshop = photoshop
        self.start_point = None
        self.end_point = None
        self.cropping = False
        # Make sure the label accepts mouse events
        self.setMouseTracking(True)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            # Start selection (position is in label coordinates)
            self.start_point = event.pos()
            self.end_point = self.start_point
            self.cropping = True
            self.update()  # trigger paintEvent to draw initial point/rect

    def mouseMoveEvent(self, event):
        if self.cropping:
            self.end_point = event.pos()
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.cropping:
            self.end_point = event.pos()
            self.cropping = False
            # perform crop only if we have a valid selection
            self.perform_crop()

    def paintEvent(self, event):
        # Let base QLabel paint (pixmap) first
        super().paintEvent(event)
        # Draw selection rectangle while cropping
        if self.start_point and self.end_point and self.cropping:
            painter = QPainter(self)
            painter.setPen(QPen(Qt.red, 2, Qt.DashLine))
            rect = QRect(self.start_point, self.end_point)
            painter.drawRect(rect)
            painter.end()

    def perform_crop(self):
        """
        Convert label coordinates to original image coordinates and crop via Editor.
        Uses the displayed pixmap size and offsets to account for aspect-ratio scaling.
        """
        if not self.editor.image:
            print("No image loaded for cropping.")
            return

        pixmap = self.pixmap()
        if pixmap is None:
            print("No pixmap displayed to use for cropping.")
            return

        # Displayed pixmap dimensions inside the label (after scaling)
        disp_w = pixmap.width()
        disp_h = pixmap.height()

        # Original image dimensions (PIL)
        img_w, img_h = self.editor.image.size

        # Guard: avoid division by zero
        if disp_w == 0 or disp_h == 0:
            print("Displayed image has zero size.")
            return

        # Scaling factors from displayed pixmap -> original image
        x_scale = img_w / disp_w
        y_scale = img_h / disp_h

        # Offsets if pixmap is centered in the label (letterbox/pillarbox)
        x_offset = (self.width() - disp_w) / 2
        y_offset = (self.height() - disp_h) / 2

        # Get selection rectangle in label coordinates and clamp inside displayed pixmap
        x1 = min(self.start_point.x(), self.end_point.x())
        x2 = max(self.start_point.x(), self.end_point.x())
        y1 = min(self.start_point.y(), self.end_point.y())
        y2 = max(self.start_point.y(), self.end_point.y())

        # Convert to pixmap-local coords (subtract offset) and then to image coords (scale)
        left = int((x1 - x_offset) * x_scale)
        top = int((y1 - y_offset) * y_scale)
        right = int((x2 - x_offset) * x_scale)
        bottom = int((y2 - y_offset) * y_scale)

        # Clamp to image bounds
        left = max(0, left)
        top = max(0, top)
        right = min(img_w, right)
        bottom = min(img_h, bottom)

        if right - left <= 0 or bottom - top <= 0:
            print("Invalid crop area (zero width/height).")
            # clear selection and redraw
            self.start_point = None
            self.end_point = None
            self.update()
            return

        # Do the crop via Editor
        self.editor.crop_image(left, top, right, bottom)

        # Refresh display through Photoshop for consistent scaling/centering
        image_path = os.path.join(self.editor.working_directory, self.editor.save_folder, self.editor.filename)
        self.photoshop.show_image(image_path)

        # Clear selection and redraw so rectangle disappears
        self.start_point = None
        self.end_point = None
        self.update()


class Photoshop():
    def __init__(self):
        self.app = QApplication([])
        self.main_window = QWidget()
        self.main_window.setWindowTitle('PhotoShop')
        self.main_window.resize(1000, 700)

        self.editor = Editor()

        # App Objects
        self.select_folder = QPushButton('Select Folder')
        self.list_widget = QListWidget()

        self.drop_down = QComboBox()
        self.drop_down.addItems(['Original', 'Mirror', 'Contrast', 'Sharpness', 'Gray'])
        self.brightness = QPushButton('Brightness')

        self.crop_left = QSpinBox()
        self.crop_left.setPrefix('Left: ')
        self.crop_left.setMaximum(10000)
        self.crop_top = QSpinBox()
        self.crop_top.setPrefix('Top: ')
        self.crop_top.setMaximum(10000)
        self.crop_right = QSpinBox()
        self.crop_right.setPrefix('Right: ')
        self.crop_right.setMaximum(10000)
        self.crop_bottom = QSpinBox()
        self.crop_bottom.setPrefix('Bottom: ')
        self.crop_bottom.setMaximum(10000)
        self.crop = QPushButton('Crop')

        self.mirror = QPushButton('Mirror')
        self.sharpness = QPushButton('Sharpness')
        self.contrast = QPushButton('Contrast')
        self.contrast_slider = QSlider(Qt.Horizontal)
        self.gray = QPushButton('B/W')
        # Create the interactive picture box (pass self so CropLabel can call show_image)
        self.picture_box = CropLabel(editor=self.editor, photoshop=self)
        self.picture_box.setMinimumSize(400, 300)
        self.undo = QPushButton('Undo')

        # Layouts
        self.master_layout = QHBoxLayout()
        self.col1 = QVBoxLayout()
        self.col2 = QVBoxLayout()

        for w in (
            self.select_folder, self.list_widget, self.drop_down, self.mirror,
            self.sharpness, self.contrast, self.gray, self.brightness,
            self.crop_left, self.crop_top, self.crop_right, self.crop_bottom,
            self.crop, self.undo, self.contrast_slider
        ):
            self.col1.addWidget(w)

        self.col2.addWidget(self.picture_box)

        self.master_layout.addLayout(self.col1, 20)
        self.master_layout.addLayout(self.col2, 80)
        self.main_window.setLayout(self.master_layout)

        # Events
        self.select_folder.clicked.connect(self.handle_select_folder)
        self.list_widget.currentTextChanged.connect(self.display_selected_image)
        self.drop_down.currentTextChanged.connect(self.handle_filter)
        self.crop.clicked.connect(self.handle_crop)
        self.mirror.clicked.connect(lambda: self.handle_direct_filter('Mirror'))
        self.brightness.clicked.connect(lambda: self.handle_direct_filter('Brightness'))
        self.sharpness.clicked.connect(lambda: self.handle_direct_filter('Sharpness'))
        self.contrast.clicked.connect(lambda: self.handle_direct_filter('Contrast'))
        self.gray.clicked.connect(lambda: self.handle_direct_filter('Gray'))
        self.undo.clicked.connect(self.handle_undo)
        self.contrast_slider.valueChanged.connect(self.handle_contrast_slider)

    def handle_crop(self):
        # Crop using spinboxes (manual numeric crop)
        if not self.editor.image:
            print('No image loaded to crop.')
            return
        try:
            left = self.crop_left.value()
            top = self.crop_top.value()
            right = self.crop_right.value()
            bottom = self.crop_bottom.value()
            self.editor.crop_image(left, top, right, bottom)
            image_path = os.path.join(self.editor.working_directory, self.editor.save_folder, self.editor.filename)
            self.show_image(image_path)
        except Exception as e:
            print(f"Can't crop because: {e}")
            return

    def handle_contrast_slider(self, value):
        if self.list_widget.currentRow() < 0:
            return
        factor = value / 10.0
        self.editor.apply_contrast(factor)
        image_path = os.path.join(self.editor.working_directory, self.editor.save_folder, self.editor.filename)
        self.show_image(image_path)

    def handle_undo(self):
        self.editor.undo()
        image_path = os.path.join(self.editor.working_directory, self.editor.save_folder, self.editor.filename)
        self.show_image(image_path)

    def handle_direct_filter(self, filter_name):
        self.editor.apply_edits(filter_name)
        image_path = os.path.join(self.editor.working_directory, self.editor.save_folder, self.editor.filename)
        self.show_image(image_path)

    def handle_select_folder(self):
        folder = QFileDialog.getExistingDirectory()
        if folder:
            self.editor.set_working_directory(folder)
            all_files = os.listdir(folder)
            # filter by typical image extensions
            image_files = [f for f in all_files if os.path.splitext(f)[1].lower() in ['.jpeg', '.png', '.jpg', '.bmp', '.gif']]
            self.list_widget.clear()
            for file in image_files:
                self.list_widget.addItem(file)

            if image_files:
                self.list_widget.setCurrentRow(0)

    def handle_filter(self):
        if not all([self.editor.image, self.editor.filename, self.editor.working_directory]):
            print('Editor not ready')
            return
        if self.list_widget.currentRow() >= 0:
            filter_name = self.drop_down.currentText()
            self.editor.apply_edits(filter_name)
            image_path = os.path.join(self.editor.working_directory, self.editor.save_folder, self.editor.filename)
            self.show_image(image_path)

    def display_selected_image(self, filename):
        if filename:
            self.editor.load_image(filename)
            image_path = os.path.join(self.editor.working_directory, filename)
            self.show_image(image_path)

    def show_image(self, path):
        """
        Centralized display method. Always use this for showing images so scaling is consistent.
        """
        if not os.path.exists(path):
            print(f"Image path not found: {path}")
            return

        pixmap = QPixmap(path)
        if pixmap.isNull():
            print("Failed to load pixmap:", path)
            return

        # Scale to fit picture_box while keeping aspect ratio
        w, h = self.picture_box.width(), self.picture_box.height()
        if w <= 0 or h <= 0:
            # fallback if widget not laid out yet
            scaled = pixmap
        else:
            scaled = pixmap.scaled(w, h, Qt.KeepAspectRatio)

        self.picture_box.setPixmap(scaled)

    def run(self):
        self.main_window.show()
        self.app.exec_()


class Editor():
    def __init__(self):
        self.image = None
        self.original = None
        self.working_directory = None
        self.filename = None
        self.save_folder = 'edits'
        self.history = []

    def save_state_for_undo(self):
        if self.image:
            self.history.append(self.image.copy())

    def crop_image(self, left, top, right, bottom):
        if self.image is None:
            print('No image loaded')
            return
        self.save_state_for_undo()
        width, height = self.image.size
        left = max(0, left)
        top = max(0, top)
        right = min(width, right)
        bottom = min(height, bottom)
        # ensure valid box
        if right - left <= 0 or bottom - top <= 0:
            print("Invalid crop box in Editor.crop_image")
            return
        cropped = self.image.crop((left, top, right, bottom))
        self.image = cropped
        self.save_image()

    def apply_contrast(self, factor):
        if self.image is None:
            print('No image Loaded')
            return
        self.save_state_for_undo()
        enhancer = ImageEnhance.Contrast(self.image)
        self.image = enhancer.enhance(factor)
        self.save_image()

    def undo(self):
        if self.history:
            self.image = self.history.pop()
            self.save_image()
        else:
            print('No history to undo.')

    def set_working_directory(self, folder_path):
        self.working_directory = folder_path

    def load_image(self, filename):
        self.filename = filename
        try:
            full_name = os.path.join(self.working_directory, filename)
            self.image = Image.open(full_name).convert("RGBA")
            self.original = self.image.copy()
            # Save initial image into edits folder for consistent pipeline
            self.save_image()
        except (FileNotFoundError, OSError) as e:
            print(f'Error loading the image: {e}')
            self.image = None
            self.original = None

    def apply_edits(self, filter_name):
        if self.image is not None:
            self.history.append(self.image.copy())

        if filter_name == 'Original':
            if self.original:
                self.image = self.original.copy()
        else:
            filter_map = {
                'Gray': lambda image: image.convert('L').convert('RGBA'),
                'Mirror': lambda image: image.transpose(Image.FLIP_LEFT_RIGHT),
                'Sharpness': lambda image: ImageEnhance.Sharpness(image).enhance(2.0),
                'Contrast': lambda image: ImageEnhance.Contrast(image).enhance(1.5),
                'Brightness': lambda image: ImageEnhance.Brightness(image).enhance(1.5)
            }

            effect = filter_map.get(filter_name)
            if effect:
                self.image = effect(self.image)

        self.save_image()

    def save_image(self):
        if not self.working_directory or not self.filename:
            return None
        path = os.path.join(self.working_directory, self.save_folder)
        os.makedirs(path, exist_ok=True)
        full_name = os.path.join(path, self.filename)
        # convert to mode suitable for saving common formats
        # If original filename extension expects RGB, convert
        ext = os.path.splitext(self.filename)[1].lower()
        save_img = self.image
        if save_img.mode in ("RGBA", "LA") and ext in ('.jpg', '.jpeg'):
            save_img = save_img.convert("RGB")
        save_img.save(full_name)
        return full_name


if __name__ == '__main__':
    app = Photoshop()
    app.run()
