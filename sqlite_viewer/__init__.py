"""
SQLite Database Viewer and Editor Flask Application

This module provides a web interface for viewing and editing SQLite databases.
It can be integrated into an existing Flask application as a blueprint.

Usage:
    # As a standalone app
    from sqlite_viewer import create_app
    app = create_app()
    app.run(debug=True)

    # As a blueprint in existing Flask app
    from flask import Flask
    from sqlite_viewer import create_sqlite_blueprint
    
    app = Flask(__name__)
    app.register_blueprint(create_sqlite_blueprint(), url_prefix='/sqlite')
"""

import os
import sqlite3
import pandas as pd
from flask import (
    Blueprint, Flask, render_template, request, redirect, 
    url_for, flash, jsonify, current_app, send_file
)
from functools import wraps
import io

# Configuration defaults
DEFAULT_CONFIG = {
    'SQLITE_VIEWER_MAX_ROWS': 1000,
    'SQLITE_VIEWER_ALLOWED_EXTENSIONS': ['.db', '.sqlite', '.sqlite3'],
    'SQLITE_VIEWER_UPLOAD_FOLDER': 'uploads',
}


def get_db_connection(db_path):
    """Create a connection to the SQLite database."""
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"Database file not found: {db_path}")
    
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def validate_db_extension(filename, allowed_extensions=None):
    """Validate that the file has an allowed SQLite extension."""
    if allowed_extensions is None:
        allowed_extensions = DEFAULT_CONFIG['SQLITE_VIEWER_ALLOWED_EXTENSIONS']
    
    ext = os.path.splitext(filename)[1].lower()
    return ext in allowed_extensions


def get_tables(conn):
    """Get list of all tables in the database."""
    cursor = conn.cursor()
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    )
    return [row[0] for row in cursor.fetchall()]


def get_table_info(conn, table_name):
    """Get column information for a table."""
    cursor = conn.cursor()
    cursor.execute(f"PRAGMA table_info({table_name})")
    columns = []
    for row in cursor.fetchall():
        columns.append({
            'cid': row[0],
            'name': row[1],
            'type': row[2],
            'notnull': row[3],
            'default_value': row[4],
            'pk': row[5]
        })
    return columns


def get_table_data(conn, table_name, limit=100, offset=0):
    """Get data from a table with pagination."""
    cursor = conn.cursor()
    
    # Get total count
    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
    total_count = cursor.fetchone()[0]
    
    # Get paginated data
    cursor.execute(f"SELECT * FROM {table_name} LIMIT ? OFFSET ?", (limit, offset))
    rows = cursor.fetchall()
    
    # Get column names
    column_names = [description[0] for description in cursor.description]
    
    # Convert to list of dicts
    data = []
    for row in rows:
        data.append(dict(zip(column_names, row)))
    
    return {
        'data': data,
        'columns': column_names,
        'total_count': total_count,
        'limit': limit,
        'offset': offset
    }


def execute_query(conn, query, params=None):
    """Execute a SQL query and return results."""
    cursor = conn.cursor()
    if params:
        cursor.execute(query, params)
    else:
        cursor.execute(query)
    
    # Check if it's a SELECT query
    if query.strip().upper().startswith('SELECT'):
        rows = cursor.fetchall()
        column_names = [description[0] for description in cursor.description]
        return {
            'success': True,
            'data': [dict(zip(column_names, row)) for row in rows],
            'columns': column_names,
            'rowcount': len(rows)
        }
    else:
        conn.commit()
        return {
            'success': True,
            'message': f"Query executed successfully. Rows affected: {cursor.rowcount}",
            'rowcount': cursor.rowcount
        }


def create_sqlite_blueprint(name='sqlite_viewer', **kwargs):
    """
    Create a Flask blueprint for SQLite database management.
    
    This blueprint can be registered with any Flask application.
    
    Args:
        name: Name for the blueprint
        **kwargs: Additional configuration options
    
    Returns:
        Flask Blueprint instance
    """
    bp = Blueprint(name, __name__, template_folder='templates', static_folder='static')
    
    # Apply configuration
    config = {**DEFAULT_CONFIG, **kwargs}
    
    @bp.context_processor
    def inject_config():
        """Inject configuration into templates."""
        return {'viewer_config': config}
    
    @bp.route('/')
    def index():
        """Main page - list databases or show upload form."""
        db_path = request.args.get('db')
        
        if db_path:
            # View specific database
            try:
                conn = get_db_connection(db_path)
                tables = get_tables(conn)
                conn.close()
                return render_template('sqlite_viewer/database.html', 
                                     db_path=db_path, 
                                     tables=tables,
                                     db_name=os.path.basename(db_path))
            except Exception as e:
                flash(f"Error opening database: {str(e)}", 'error')
                return redirect(url_for('.index'))
        
        return render_template('sqlite_viewer/index.html')
    
    @bp.route('/upload', methods=['POST'])
    def upload_database():
        """Upload a SQLite database file."""
        if 'database' not in request.files:
            flash('No file selected', 'error')
            return redirect(url_for('.index'))
        
        file = request.files['database']
        
        if file.filename == '':
            flash('No file selected', 'error')
            return redirect(url_for('.index'))
        
        if not validate_db_extension(file.filename):
            flash('Invalid file type. Please upload a SQLite database (.db, .sqlite)', 'error')
            return redirect(url_for('.index'))
        
        # Save uploaded file
        upload_folder = current_app.config.get('UPLOAD_FOLDER', 
                                               config['SQLITE_VIEWER_UPLOAD_FOLDER'])
        os.makedirs(upload_folder, exist_ok=True)
        
        db_path = os.path.join(upload_folder, file.filename)
        file.save(db_path)
        
        flash(f'Database "{file.filename}" uploaded successfully!', 'success')
        return redirect(url_for('.index', db=db_path))
    
    @bp.route('/open', methods=['POST'])
    def open_database():
        """Open an existing database file by path."""
        db_path = request.form.get('db_path')
        
        if not db_path:
            flash('No database path provided', 'error')
            return redirect(url_for('.index'))
        
        if not os.path.exists(db_path):
            flash('Database file not found', 'error')
            return redirect(url_for('.index'))
        
        if not validate_db_extension(db_path):
            flash('Invalid database file extension', 'error')
            return redirect(url_for('.index'))
        
        return redirect(url_for('.index', db=db_path))
    
    @bp.route('/database/<path:db_path>/table/<table_name>')
    def view_table(db_path, table_name):
        """View table data with pagination."""
        try:
            conn = get_db_connection(db_path)
            
            # Get pagination parameters
            page = request.args.get('page', 1, type=int)
            limit = request.args.get('limit', 50, type=int)
            limit = min(limit, config['SQLITE_VIEWER_MAX_ROWS'])
            offset = (page - 1) * limit
            
            # Get table data
            result = get_table_data(conn, table_name, limit, offset)
            
            # Get column info
            columns_info = get_table_info(conn, table_name)
            
            conn.close()
            
            # Calculate pagination
            total_pages = (result['total_count'] + limit - 1) // limit
            
            return render_template('sqlite_viewer/table.html',
                                 db_path=db_path,
                                 db_name=os.path.basename(db_path),
                                 table_name=table_name,
                                 columns=result['columns'],
                                 data=result['data'],
                                 columns_info=columns_info,
                                 page=page,
                                 limit=limit,
                                 total_pages=total_pages,
                                 total_count=result['total_count'])
        except Exception as e:
            flash(f"Error loading table: {str(e)}", 'error')
            return redirect(url_for('.index', db=db_path))
    
    @bp.route('/database/<path:db_path>/query', methods=['GET', 'POST'])
    def execute_sql_query(db_path):
        """Execute custom SQL queries."""
        result = None
        query = ""
        error = None
        
        try:
            conn = get_db_connection(db_path)
            
            if request.method == 'POST':
                query = request.form.get('query', '')
                
                # Prevent multiple statements for security
                if ';' in query.strip().rstrip(';').split(';')[-1]:
                    # Multiple statements detected
                    statements = [s.strip() for s in query.split(';') if s.strip()]
                    results = []
                    for stmt in statements:
                        try:
                            res = execute_query(conn, stmt)
                            results.append(res)
                        except Exception as e:
                            results.append({'success': False, 'error': str(e)})
                            break
                    
                    if results:
                        result = results[-1] if len(results) == 1 else {
                            'success': all(r.get('success', False) for r in results),
                            'results': results
                        }
                else:
                    try:
                        result = execute_query(conn, query)
                    except Exception as e:
                        error = str(e)
            
            tables = get_tables(conn)
            conn.close()
            
            return render_template('sqlite_viewer/query.html',
                                 db_path=db_path,
                                 db_name=os.path.basename(db_path),
                                 tables=tables,
                                 query=query,
                                 result=result,
                                 error=error)
        except Exception as e:
            flash(f"Error: {str(e)}", 'error')
            return redirect(url_for('.index', db=db_path))
    
    @bp.route('/database/<path:db_path>/table/<table_name>/edit', methods=['POST'])
    def edit_table_row(db_path, table_name):
        """Edit or delete a table row."""
        action = request.form.get('action')
        
        try:
            conn = get_db_connection(db_path)
            columns_info = get_table_info(conn, table_name)
            
            # Find primary key columns
            pk_columns = [col['name'] for col in columns_info if col['pk']]
            
            if action == 'delete':
                # Delete row
                where_clause = ' AND '.join([f"{col} = ?" for col in pk_columns])
                values = [request.form.get(col) for col in pk_columns]
                
                query = f"DELETE FROM {table_name} WHERE {where_clause}"
                cursor = conn.cursor()
                cursor.execute(query, values)
                conn.commit()
                
                flash('Row deleted successfully', 'success')
            
            elif action == 'update':
                # Update row
                set_clause = ', '.join([f"{col['name']} = ?" for col in columns_info 
                                       if col['name'] not in pk_columns])
                where_clause = ' AND '.join([f"{col} = ?" for col in pk_columns])
                
                values = []
                for col in columns_info:
                    if col['name'] not in pk_columns:
                        values.append(request.form.get(col['name']))
                for col in pk_columns:
                    values.append(request.form.get(col))
                
                query = f"UPDATE {table_name} SET {set_clause} WHERE {where_clause}"
                cursor = conn.cursor()
                cursor.execute(query, values)
                conn.commit()
                
                flash('Row updated successfully', 'success')
            
            elif action == 'insert':
                # Insert new row
                columns = [col['name'] for col in columns_info]
                placeholders = ', '.join(['?' for _ in columns])
                columns_str = ', '.join(columns)
                values = [request.form.get(col) for col in columns]
                
                query = f"INSERT INTO {table_name} ({columns_str}) VALUES ({placeholders})"
                cursor = conn.cursor()
                cursor.execute(query, values)
                conn.commit()
                
                flash('Row inserted successfully', 'success')
            
            conn.close()
            
        except Exception as e:
            flash(f"Error: {str(e)}", 'error')
        
        return redirect(url_for('.view_table', db_path=db_path, table_name=table_name))
    
    @bp.route('/database/<path:db_path>/export/<table_name>')
    def export_table(db_path, table_name):
        """Export table data as CSV."""
        try:
            conn = get_db_connection(db_path)
            
            # Get all data
            cursor = conn.cursor()
            cursor.execute(f"SELECT * FROM {table_name}")
            rows = cursor.fetchall()
            column_names = [description[0] for description in cursor.description]
            
            conn.close()
            
            # Create CSV
            output = io.StringIO()
            df = pd.DataFrame([dict(zip(column_names, row)) for row in rows])
            df.to_csv(output, index=False)
            output.seek(0)
            
            return send_file(
                io.BytesIO(output.getvalue().encode('utf-8')),
                mimetype='text/csv',
                as_attachment=True,
                download_name=f"{table_name}.csv"
            )
        except Exception as e:
            flash(f"Error exporting table: {str(e)}", 'error')
            return redirect(url_for('.view_table', db_path=db_path, table_name=table_name))
    
    @bp.route('/database/<path:db_path>/structure')
    def view_structure(db_path):
        """View database structure (all tables and their schemas)."""
        try:
            conn = get_db_connection(db_path)
            tables = get_tables(conn)
            
            structure = {}
            for table in tables:
                columns = get_table_info(conn, table)
                structure[table] = columns
            
            conn.close()
            
            return render_template('sqlite_viewer/structure.html',
                                 db_path=db_path,
                                 db_name=os.path.basename(db_path),
                                 tables=tables,
                                 structure=structure)
        except Exception as e:
            flash(f"Error: {str(e)}", 'error')
            return redirect(url_for('.index', db=db_path))
    
    @bp.app_template_filter('get_pk_columns')
    def get_pk_columns_filter(columns_info):
        """Template filter to get primary key column names."""
        return [col['name'] for col in columns_info if col['pk']]
    
    return bp


def create_app(config=None):
    """
    Create a standalone Flask application for SQLite database management.
    
    Args:
        config: Optional configuration dictionary
    
    Returns:
        Flask application instance
    """
    app = Flask(__name__)
    app.secret_key = config.get('SECRET_KEY', 'dev-secret-key-change-in-production') if config else 'dev-secret-key-change-in-production'
    
    if config:
        app.config.update(config)
    
    # Register the blueprint
    blueprint = create_sqlite_blueprint()
    app.register_blueprint(blueprint)
    
    return app


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='0.0.0.0', port=5000)
