# Smart Course Organizer

A production-grade desktop application for organizing and renaming video course files with transaction-safe execution, undo/redo support, and a professional UI.

## Features

- **Infinite Nested Folders**: Handle complex course structures.
- **Drag & Drop**: Reorder lessons and folders easily.
- **Rename Preview**: See changes before applying them.
- **Safe Execution**: Two-phase staging rename to prevent data loss.
- **Undo/Redo**: Full history of operations using SQLite.
- **Conflict Resolution**: Detect and resolve duplicate names or illegal characters.
- **Session Management**: Save and load your work.
- **Configurable Rules**: Custom regex and templates.

## Installation

1.  **Clone the repository**:

    ```bash
    git clone <repository_url>
    cd smart_course_organizer
    ```

2.  **Install dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

## Usage

1.  **Run the application**:

    ```bash
    python app.py
    ```

2.  **Open a Course**:
    - Click "Open Folder" and select the root directory of your course.

3.  **Organize**:
    - Drag and drop files/folders to reorder.
    - Right-click to add placeholder lessons or delete items.

4.  **Rename**:
    - Go to settings to configure cleaning rules.
    - Click "Generate Plan" to preview changes.
    - Resolve any conflicts in the plan table.
    - Click "Apply" to execute changes.

## Development

- **Tests**:

  ```bash
  python -m pytest tests/
  ```

- **Build Executable**:
  ```bash
  python -m PyInstaller main.spec
  ```

## Architecture

- **Core**: Pure Python logic (Clean Architecture).
- **Infrastructure**: File system and storage adapters.
- **UI**: PySide6 (Qt) implementation.
