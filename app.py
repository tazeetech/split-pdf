"""
Split PDF Tool - Flask Backend
Splits PDF files by pages or page ranges using PyMuPDF
"""

import os
import logging
import tempfile
import shutil
from flask import Flask, request, jsonify, send_file, render_template, Response
from werkzeug.utils import secure_filename
from datetime import datetime
import uuid
import zipfile
from io import BytesIO
import time

try:
    import fitz  # PyMuPDF
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

# Configure logging
try:
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('app.log'),
            logging.StreamHandler()
        ]
    )
except Exception:
    # If file logging fails (e.g., permission issues on Render), use only StreamHandler
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[logging.StreamHandler()]
    )
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Configuration
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max file size
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['OUTPUT_FOLDER'] = 'outputs'

# Allowed file extensions
ALLOWED_EXTENSIONS = {'pdf'}

# Create necessary directories
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['OUTPUT_FOLDER'], exist_ok=True)

# In-memory storage for multiple file downloads (session-based)
# Format: {session_id: {'files': [file_paths], 'created': timestamp}}
file_sessions = {}
SESSION_TIMEOUT = 3600  # 1 hour


def allowed_file(filename):
    """Check if the uploaded file has an allowed extension."""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def parse_page_ranges(page_ranges_str, total_pages):
    """
    Parse page range string into list of page numbers.
    Supports formats like: "1,3,5-7,10" or "1-3,5,7-9"
    Returns list of page indices (0-based).
    """
    if not page_ranges_str or not page_ranges_str.strip():
        return []
    
    pages = []
    ranges = page_ranges_str.replace(' ', '').split(',')
    
    for r in ranges:
        if '-' in r:
            # Range like "5-7"
            start, end = r.split('-', 1)
            try:
                start_page = int(start) - 1  # Convert to 0-based
                end_page = int(end)  # Keep 1-based for range
                
                # Validate range
                if start_page < 0:
                    start_page = 0
                if end_page > total_pages:
                    end_page = total_pages
                if start_page >= end_page:
                    continue
                    
                pages.extend(range(start_page, end_page))
            except ValueError:
                continue
        else:
            # Single page
            try:
                page_num = int(r) - 1  # Convert to 0-based
                if 0 <= page_num < total_pages:
                    pages.append(page_num)
            except ValueError:
                continue
    
    # Remove duplicates and sort
    return sorted(list(set(pages)))


def split_pdf_by_pages(input_path, output_dir, page_ranges, split_mode='single'):
    """
    Split PDF by page ranges.
    
    Args:
        input_path: Path to input PDF
        output_dir: Directory to save output files
        page_ranges: List of page indices (0-based) or list of ranges
        split_mode: 'single' (one file per page) or 'range' (one file per range)
    
    Returns:
        (success, output_paths_or_error)
    """
    try:
        base_name = os.path.splitext(os.path.basename(input_path))[0]
        pdf_doc = fitz.open(input_path)
        total_pages = len(pdf_doc)
        
        output_paths = []
        
        if split_mode == 'single':
            # Split into individual pages
            for page_num in page_ranges:
                if 0 <= page_num < total_pages:
                    try:
                        new_doc = fitz.open()
                        new_doc.insert_pdf(pdf_doc, from_page=page_num, to_page=page_num)
                        output_filename = f"{base_name}_page_{page_num + 1}.pdf"
                        output_path = os.path.join(output_dir, output_filename)
                        
                        # Save PDF with incremental write (more reliable)
                        new_doc.save(output_path, incremental=False, encryption=fitz.PDF_ENCRYPT_NONE)
                        new_doc.close()
                        
                        # Verify PDF is valid by trying to reopen it
                        verify_doc = fitz.open(output_path)
                        if len(verify_doc) > 0:
                            verify_doc.close()
                            if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
                                output_paths.append(output_path)
                            else:
                                logger.error(f"File exists but is empty: {output_path}")
                        else:
                            logger.error(f"Created PDF has no pages: {output_path}")
                            verify_doc.close()
                    except Exception as e:
                        logger.error(f"Error creating page {page_num + 1}: {str(e)}")
                        continue
        else:
            # Split by ranges (group consecutive pages)
            if not page_ranges:
                return False, "No pages selected"
            
            # Group consecutive pages
            ranges = []
            start = page_ranges[0]
            end = page_ranges[0]
            
            for i in range(1, len(page_ranges)):
                if page_ranges[i] == end + 1:
                    end = page_ranges[i]
                else:
                    ranges.append((start, end))
                    start = page_ranges[i]
                    end = page_ranges[i]
            ranges.append((start, end))
            
            # Create one PDF per range
            for idx, (start_page, end_page) in enumerate(ranges):
                try:
                    new_doc = fitz.open()
                    new_doc.insert_pdf(pdf_doc, from_page=start_page, to_page=end_page)
                    output_filename = f"{base_name}_pages_{start_page + 1}-{end_page + 1}.pdf"
                    output_path = os.path.join(output_dir, output_filename)
                    
                    # Save PDF with incremental write (more reliable)
                    new_doc.save(output_path, incremental=False, encryption=fitz.PDF_ENCRYPT_NONE)
                    new_doc.close()
                    
                    # Verify PDF is valid by trying to reopen it
                    verify_doc = fitz.open(output_path)
                    if len(verify_doc) > 0:
                        verify_doc.close()
                        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
                            output_paths.append(output_path)
                        else:
                            logger.error(f"File exists but is empty: {output_path}")
                    else:
                        logger.error(f"Created PDF has no pages: {output_path}")
                        verify_doc.close()
                except Exception as e:
                    logger.error(f"Error creating range {start_page + 1}-{end_page + 1}: {str(e)}")
                    continue
        
        pdf_doc.close()
        
        if output_paths:
            return True, output_paths
        else:
            return False, "No pages were extracted"
            
    except Exception as e:
        logger.error(f"Split error: {str(e)}")
        return False, f"Split error: {str(e)}"


def split_pdf_every_n_pages(input_path, output_dir, n_pages):
    """
    Split PDF into multiple files, each containing n pages.
    """
    try:
        base_name = os.path.splitext(os.path.basename(input_path))[0]
        pdf_doc = fitz.open(input_path)
        total_pages = len(pdf_doc)
        
        output_paths = []
        
        for start in range(0, total_pages, n_pages):
            end = min(start + n_pages - 1, total_pages - 1)
            try:
                new_doc = fitz.open()
                new_doc.insert_pdf(pdf_doc, from_page=start, to_page=end)
                output_filename = f"{base_name}_part_{start // n_pages + 1}.pdf"
                output_path = os.path.join(output_dir, output_filename)
                
                # Save PDF with incremental write (more reliable)
                new_doc.save(output_path, incremental=False, encryption=fitz.PDF_ENCRYPT_NONE)
                new_doc.close()
                
                # Verify PDF is valid by trying to reopen it
                verify_doc = fitz.open(output_path)
                if len(verify_doc) > 0:
                    verify_doc.close()
                    if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
                        output_paths.append(output_path)
                    else:
                        logger.error(f"File exists but is empty: {output_path}")
                else:
                    logger.error(f"Created PDF has no pages: {output_path}")
                    verify_doc.close()
            except Exception as e:
                logger.error(f"Error creating part {start // n_pages + 1}: {str(e)}")
                continue
        
        pdf_doc.close()
        
        if output_paths:
            return True, output_paths
        else:
            return False, "No files were created"
        
    except Exception as e:
        logger.error(f"Split error: {str(e)}")
        return False, f"Split error: {str(e)}"


@app.route('/', methods=['GET'])
def home():
    return render_template('index.html')


@app.route('/health', methods=['GET'])
def health():
    return jsonify({
        'status': 'OK',
        'service': 'Split PDF Tool',
        'pdf_library_available': PDF_AVAILABLE,
        'timestamp': datetime.utcnow().isoformat()
    })


@app.route('/info', methods=['GET'])
def info():
    return jsonify({
        'service': 'Split PDF Tool',
        'version': '1.0.0',
        'supported_formats': list(ALLOWED_EXTENSIONS),
        'max_file_size_mb': app.config['MAX_CONTENT_LENGTH'] // (1024 * 1024),
        'pdf_library_available': PDF_AVAILABLE,
        'endpoints': {
            'split': 'POST /split - Split PDF file',
            'get_pages': 'POST /get_pages - Get PDF page count',
            'health': 'GET /health - Health check',
            'info': 'GET /info - Service information'
        }
    })


@app.route('/get_pages', methods=['POST'])
def get_pages():
    """Get the number of pages in the uploaded PDF."""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400

        if not allowed_file(file.filename):
            return jsonify({'error': 'Invalid file type. Only .pdf files are allowed.'}), 400

        if not PDF_AVAILABLE:
            return jsonify({'error': 'PDF library not available'}), 500

        # Save temporarily
        filename = secure_filename(file.filename)
        unique_id = str(uuid.uuid4())[:8]
        filename = f"{unique_id}_{filename}"
        upload_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(upload_path)

        try:
            pdf_doc = fitz.open(upload_path)
            page_count = len(pdf_doc)
            pdf_doc.close()
            
            return jsonify({
                'success': True,
                'page_count': page_count,
                'filename': file.filename
            })
        finally:
            # Clean up
            try:
                if os.path.exists(upload_path):
                    os.remove(upload_path)
            except Exception as e:
                logger.error(f"Cleanup error: {str(e)}")

    except Exception as e:
        logger.error(f"Get pages error: {str(e)}")
        return jsonify({'error': f'Error reading PDF: {str(e)}'}), 500


@app.route('/split', methods=['POST'])
def split_file():
    """Split PDF file based on provided options."""
    try:
        if 'file' not in request.files:
            logger.warning("No file uploaded")
            return jsonify({'error': 'No file uploaded'}), 400

        file = request.files['file']
        if file.filename == '':
            logger.warning("No file selected")
            return jsonify({'error': 'No file selected'}), 400

        if not allowed_file(file.filename):
            logger.warning(f"Invalid file type: {file.filename}")
            return jsonify({'error': 'Invalid file type. Only .pdf files are allowed.'}), 400

        if not PDF_AVAILABLE:
            return jsonify({'error': 'PDF library not available. Please install PyMuPDF.'}), 500

        # Get split options
        split_mode = request.form.get('split_mode', 'pages')  # 'pages', 'every_n', 'range'
        page_ranges_str = request.form.get('page_ranges', '')
        every_n_pages = request.form.get('every_n_pages', '')

        filename = secure_filename(file.filename)
        unique_id = str(uuid.uuid4())[:8]
        filename = f"{unique_id}_{filename}"

        upload_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(upload_path)
        logger.info(f"File uploaded to {upload_path}")

        temp_output_dir = tempfile.mkdtemp()
        try:
            # Get total pages first
            pdf_doc = fitz.open(upload_path)
            total_pages = len(pdf_doc)
            pdf_doc.close()

            # Perform split based on mode
            if split_mode == 'every_n':
                # Split every N pages
                try:
                    n = int(every_n_pages)
                    if n < 1:
                        return jsonify({'error': 'Number of pages must be at least 1'}), 400
                    success, result = split_pdf_every_n_pages(upload_path, temp_output_dir, n)
                except ValueError:
                    return jsonify({'error': 'Invalid number of pages'}), 400
            else:
                # Split by page ranges
                if not page_ranges_str:
                    return jsonify({'error': 'Please specify page ranges'}), 400
                
                page_indices = parse_page_ranges(page_ranges_str, total_pages)
                if not page_indices:
                    return jsonify({'error': 'No valid pages selected'}), 400
                
                success, result = split_pdf_by_pages(
                    upload_path, 
                    temp_output_dir, 
                    page_indices,
                    split_mode='single' if split_mode == 'pages' else 'range'
                )

            if success:
                output_paths = result
                
                if len(output_paths) == 1:
                    # Return single file directly
                    file_path = output_paths[0]
                    # Verify file exists and is readable
                    if not os.path.exists(file_path):
                        return jsonify({'error': 'Output file not found'}), 500
                    file_size = os.path.getsize(file_path)
                    if file_size == 0:
                        return jsonify({'error': 'Output file is empty'}), 500
                    
                    # Verify PDF is valid one more time before sending
                    try:
                        verify_doc = fitz.open(file_path)
                        if len(verify_doc) == 0:
                            verify_doc.close()
                            return jsonify({'error': 'PDF file is invalid'}), 500
                        verify_doc.close()
                    except Exception as e:
                        logger.error(f"PDF validation failed: {str(e)}")
                        return jsonify({'error': 'PDF file is corrupted'}), 500
                    
                    # Read file as binary and send it
                    try:
                        with open(file_path, 'rb') as f:
                            file_data = f.read()
                        
                        # Verify we read the correct amount
                        if len(file_data) != file_size:
                            return jsonify({'error': 'File read error'}), 500
                        
                        # Verify PDF header
                        if not file_data.startswith(b'%PDF'):
                            return jsonify({'error': 'Invalid PDF file format'}), 500
                        
                        response = Response(
                            file_data,
                            mimetype='application/pdf',
                            headers={
                                'Content-Disposition': f'attachment; filename="{os.path.basename(file_path)}"',
                                'Content-Length': str(file_size),
                                'Content-Type': 'application/pdf'
                            }
                        )
                        return response
                    except Exception as e:
                        logger.error(f"Error reading file: {str(e)}")
                        return jsonify({'error': 'Failed to read output file'}), 500
                else:
                    # Multiple files - store them and return download info
                    session_id = str(uuid.uuid4())
                    
                    # Copy files to a persistent location (or keep in temp with session tracking)
                    # For now, we'll keep them in temp_output_dir and track the session
                    # Note: In production, you might want to copy to a more persistent location
                    file_info = []
                    for idx, output_path in enumerate(output_paths):
                        file_info.append({
                            'index': idx,
                            'filename': os.path.basename(output_path),
                            'download_url': f'/download/{session_id}/{idx}'
                        })
                    
                    # Store session info (in production, use Redis or database)
                    file_sessions[session_id] = {
                        'files': output_paths,
                        'temp_dir': temp_output_dir,
                        'created': time.time()
                    }
                    
                    # Don't clean up temp_output_dir yet - it will be cleaned when session expires
                    # Return JSON with download info
                    return jsonify({
                        'success': True,
                        'session_id': session_id,
                        'file_count': len(output_paths),
                        'files': file_info
                    })
            else:
                logger.error(f"Split failed: {result}")
                # Clean up temp directory on error
                try:
                    if os.path.exists(temp_output_dir):
                        shutil.rmtree(temp_output_dir)
                except Exception as e:
                    logger.error(f"Cleanup temp dir error: {str(e)}")
                return jsonify({'error': result}), 500
                
        finally:
            # Cleanup upload file (output files are handled by session cleanup for successful splits)
            try:
                if os.path.exists(upload_path):
                    os.remove(upload_path)
            except Exception as e:
                logger.error(f"Cleanup upload error: {str(e)}")
            # Note: temp_output_dir cleanup for successful splits is handled by session expiration

    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return jsonify({'error': 'An unexpected error occurred. Please try again.'}), 500


@app.errorhandler(413)
def too_large(e):
    return jsonify({'error': 'File too large. Maximum size is 50MB.'}), 413


@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Endpoint not found'}), 404


@app.route('/download/<session_id>/<int:file_index>', methods=['GET'])
def download_file(session_id, file_index):
    """Download an individual file from a split session."""
    try:
        # Clean up expired sessions
        cleanup_expired_sessions()
        
        if session_id not in file_sessions:
            return jsonify({'error': 'Session not found or expired'}), 404
        
        session = file_sessions[session_id]
        files = session['files']
        
        if file_index < 0 or file_index >= len(files):
            return jsonify({'error': 'Invalid file index'}), 400
        
        file_path = files[file_index]
        
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404
        
        file_size = os.path.getsize(file_path)
        if file_size == 0:
            return jsonify({'error': 'File is empty'}), 500
        
        # Verify PDF is valid before sending
        try:
            verify_doc = fitz.open(file_path)
            if len(verify_doc) == 0:
                verify_doc.close()
                return jsonify({'error': 'PDF file is invalid'}), 500
            verify_doc.close()
        except Exception as e:
            logger.error(f"PDF validation failed: {str(e)}")
            return jsonify({'error': 'PDF file is corrupted'}), 500
        
        # Read file as binary and send it
        try:
            with open(file_path, 'rb') as f:
                file_data = f.read()
            
            # Verify we read the correct amount
            if len(file_data) != file_size:
                return jsonify({'error': 'File read error'}), 500
            
            # Verify PDF header
            if not file_data.startswith(b'%PDF'):
                return jsonify({'error': 'Invalid PDF file format'}), 500
            
            response = Response(
                file_data,
                mimetype='application/pdf',
                headers={
                    'Content-Disposition': f'attachment; filename="{os.path.basename(file_path)}"',
                    'Content-Length': str(file_size),
                    'Content-Type': 'application/pdf'
                }
            )
            return response
        except Exception as e:
            logger.error(f"Error reading file: {str(e)}")
            return jsonify({'error': 'Failed to read file'}), 500
        
    except Exception as e:
        logger.error(f"Download error: {str(e)}")
        return jsonify({'error': 'Failed to download file'}), 500


def cleanup_expired_sessions():
    """Remove expired sessions and clean up their files."""
    current_time = time.time()
    expired_sessions = []
    
    for session_id, session_data in file_sessions.items():
        if current_time - session_data['created'] > SESSION_TIMEOUT:
            expired_sessions.append(session_id)
    
    for session_id in expired_sessions:
        session_data = file_sessions.pop(session_id, None)
        if session_data:
            try:
                temp_dir = session_data.get('temp_dir')
                if temp_dir and os.path.exists(temp_dir):
                    shutil.rmtree(temp_dir)
                    logger.info(f"Cleaned up expired session: {session_id}")
            except Exception as e:
                logger.error(f"Error cleaning up session {session_id}: {str(e)}")


@app.errorhandler(500)
def internal_error(e):
    logger.error(f"Internal server error: {str(e)}")
    return jsonify({'error': 'Internal server error. Please try again.'}), 500


if __name__ == '__main__':
    logger.info("Starting Split PDF Tool service")
    if not PDF_AVAILABLE:
        logger.warning("PyMuPDF not available. Please install it: pip install PyMuPDF")
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)

