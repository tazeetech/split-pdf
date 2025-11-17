# Split PDF Tool - Toolverse

A modern, advanced, and responsive Flask-based web application for splitting PDF files by pages or page ranges. Built with Python and PyMuPDF.

## Features

- ✅ Split PDF by specific pages (e.g., 1,3,5-7,10)
- ✅ Split PDF every N pages
- ✅ Interactive page selector
- ✅ Multiple output files (ZIP download)
- ✅ Modern, responsive UI matching Toolverse design
- ✅ Secure file handling
- ✅ RESTful API endpoints

## Requirements

- Python 3.8+
- PyMuPDF (fitz)
- Flask

## Quick Start

### Local Development

1. Create virtual environment (optional but recommended):
```bash
python -m venv venv
venv\Scripts\activate  # On Windows
# OR
source venv/bin/activate  # On macOS/Linux
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Run the application:
```bash
python app.py
```

The service will be available at `http://localhost:5000`

## API Endpoints

### POST /split
Split a PDF file based on provided options.

**Request:**
- Method: POST
- Content-Type: multipart/form-data
- Body: 
  - `file`: PDF file
  - `split_mode`: 'pages' or 'every_n'
  - `page_ranges`: Page ranges string (e.g., "1,3,5-7,10")
  - `every_n_pages`: Number of pages per file (for 'every_n' mode)
  - `output_format`: 'zip' or 'individual'

**Response:**
- Success (200): ZIP file or PDF file download
- Error (400/500): JSON error message

### POST /get_pages
Get the number of pages in the uploaded PDF.

**Request:**
- Method: POST
- Content-Type: multipart/form-data
- Body: `file`: PDF file

**Response:**
```json
{
  "success": true,
  "page_count": 10,
  "filename": "example.pdf"
}
```

### GET /health
Check service health and PDF library availability.

**Response:**
```json
{
  "status": "OK",
  "service": "Split PDF Tool",
  "pdf_library_available": true,
  "timestamp": "2024-01-01T00:00:00.000000"
}
```

### GET /info
Get service information and available endpoints.

## Usage Examples

### Split by Specific Pages
Upload a PDF and specify pages like: `1,3,5-7,10`

### Split Every N Pages
Upload a PDF and set "Pages per File" to 5 to split into files with 5 pages each.

## Configuration

- Maximum file size: 50MB (configurable in `app.py`)
- Upload folder: `uploads/`
- Output folder: `outputs/`

## File Structure

```
split pdf/
├── app.py                 # Flask application
├── requirements.txt        # Python dependencies
├── README.md              # This file
├── templates/
│   └── index.html         # Main UI template
└── static/
    ├── css/
    │   └── style.css      # Custom styles (optional)
    └── js/
        └── script.js      # Frontend JavaScript
```

## Notes

- All uploaded files are automatically cleaned up after processing
- Multiple output files are packaged in a ZIP archive
- The tool preserves PDF quality and formatting
- Maximum file size is 50MB by default

## License

Part of the Toolverse suite of tools.



