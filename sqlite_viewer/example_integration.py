"""
Example: Integrating SQLite Viewer into an existing Flask application

This example shows how to add the SQLite viewer to your existing Flask app.
"""

from flask import Flask
from sqlite_viewer import create_sqlite_blueprint

# Create your main Flask application
app = Flask(__name__)
app.secret_key = 'your-secret-key-here'  # Required for flash messages

# Configure upload folder (optional)
app.config['UPLOAD_FOLDER'] = 'uploads'

# Register the SQLite viewer blueprint
# The url_prefix determines where the viewer will be accessible
sqlite_bp = create_sqlite_blueprint(
    name='sqlite_viewer',
    SQLITE_VIEWER_MAX_ROWS=500,  # Custom configuration
)
app.register_blueprint(sqlite_bp, url_prefix='/sqlite')


# Your existing routes
@app.route('/')
def home():
    return """
    <h1>My Application</h1>
    <ul>
        <li><a href="/sqlite">Open SQLite Database Viewer</a></li>
    </ul>
    """


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
