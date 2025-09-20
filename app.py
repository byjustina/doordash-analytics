from flask import Flask, render_template, request, jsonify, send_file
import pandas as pd
import plotly.graph_objs as go
import plotly.utils
import json
import os
from werkzeug.utils import secure_filename
import io
import base64
from datetime import datetime
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend
import matplotlib.pyplot as plt

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['UPLOAD_FOLDER'] = 'uploads'

# Create uploads directory if it doesn't exist
os.makedirs('uploads', exist_ok=True)
os.makedirs('static', exist_ok=True)

ALLOWED_EXTENSIONS = {'csv'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def analyze_doordash_data(df):
    """Analyze DoorDash data and return results"""
    try:
        # Debug: Print available columns
        print(f"Available columns: {list(df.columns)}")
        print(f"DataFrame shape: {df.shape}")
        print(f"First few rows:\n{df.head()}")
        
        # Try to identify the correct columns
        date_cols = [col for col in df.columns if any(keyword in col.lower() for keyword in ['date', 'time', 'created', 'order'])]
        amount_cols = [col for col in df.columns if any(keyword in col.lower() for keyword in ['amount', 'total', 'subtotal', 'price'])]
        restaurant_cols = [col for col in df.columns if any(keyword in col.lower() for keyword in ['store', 'restaurant', 'merchant', 'vendor'])]
        
        print(f"Found date columns: {date_cols}")
        print(f"Found amount columns: {amount_cols}")
        print(f"Found restaurant columns: {restaurant_cols}")
        
        if not date_cols or not amount_cols or not restaurant_cols:
            available_cols = ", ".join(df.columns)
            return None, f"Could not identify required columns. Available columns: {available_cols}. Please ensure your CSV has date, amount, and restaurant columns."
        
        date_col = date_cols[0]
        # Prefer SUBTOTAL over UNIT_PRICE if both are available
        if 'SUBTOTAL' in [col.upper() for col in amount_cols]:
            amount_col = next(col for col in amount_cols if col.upper() == 'SUBTOTAL')
        else:
            amount_col = amount_cols[0]
        restaurant_col = restaurant_cols[0]
        
        print(f"Using columns - Date: {date_col}, Amount: {amount_col}, Restaurant: {restaurant_col}")
        
        # Convert date column to datetime with error handling
        try:
            df[date_col] = pd.to_datetime(df[date_col])
        except Exception as date_error:
            return None, f"Error converting date column '{date_col}' to datetime: {str(date_error)}"
        
        # Convert amount column to numeric with error handling
        try:
            df[amount_col] = pd.to_numeric(df[amount_col], errors='coerce')
            # Remove rows with invalid amounts
            df = df.dropna(subset=[amount_col])
        except Exception as amount_error:
            return None, f"Error converting amount column '{amount_col}' to numeric: {str(amount_error)}"
        
        # Filter for 2024 onwards
        df_filtered = df[df[date_col].dt.year >= 2024].copy()
        
        if df_filtered.empty:
            return None, "No data found from 2024 onwards."
        
        # Add year-month column
        df_filtered['YearMonth'] = df_filtered[date_col].dt.to_period('M')
        
        # Group by month and sum spending
        monthly_spending = df_filtered.groupby('YearMonth')[amount_col].sum()
        
        # Get top restaurant per month
        def top_restaurant(group):
            return group.groupby(restaurant_col)[amount_col].sum().idxmax()
        
        top_rest_by_month = df_filtered.groupby('YearMonth').apply(top_restaurant)
        
        # Create summary DataFrame
        summary_df = pd.DataFrame({
            'Total Spent': monthly_spending,
            'Top Restaurant': top_rest_by_month
        })
        
        # Calculate statistics
        stats = {
            'total_spending': float(summary_df['Total Spent'].sum()),
            'avg_monthly': float(summary_df['Total Spent'].mean()),
            'max_month': str(summary_df['Total Spent'].idxmax()),
            'max_amount': float(summary_df['Total Spent'].max()),
            'months_analyzed': len(summary_df)
        }
        
        return {
            'summary_df': summary_df,
            'stats': stats,
            'monthly_spending': monthly_spending,
            'column_mapping': {
                'date': date_col,
                'amount': amount_col,
                'restaurant': restaurant_col
            }
        }, None
        
    except Exception as e:
        return None, f"Error analyzing data: {str(e)}"

def create_plotly_charts(monthly_spending):
    """Create Plotly charts for web display"""
    months = [str(period) for period in monthly_spending.index]
    amounts = monthly_spending.values
    
    # Bar chart
    bar_chart = go.Figure(data=[
        go.Bar(
            x=months,
            y=amounts,
            marker_color='steelblue',
            text=[f'${amount:.0f}' for amount in amounts],
            textposition='outside'
        )
    ])
    
    bar_chart.update_layout(
        title='Monthly Spending (2024-2025)',
        xaxis_title='Month/Year',
        yaxis_title='Amount Spent ($)',
        template='plotly_white',
        height=400
    )
    
    # Line chart with trend
    line_chart = go.Figure()
    
    line_chart.add_trace(go.Scatter(
        x=months,
        y=amounts,
        mode='lines+markers',
        name='Monthly Spending',
        line=dict(color='darkorange', width=2),
        marker=dict(size=6)
    ))
    
    # Add trend line
    import numpy as np
    x_numeric = list(range(len(amounts)))
    z = np.polyfit(x_numeric, amounts, 1)
    trend_line = np.poly1d(z)
    
    line_chart.add_trace(go.Scatter(
        x=months,
        y=trend_line(x_numeric),
        mode='lines',
        name='Trend Line',
        line=dict(color='red', width=2, dash='dash')
    ))
    
    line_chart.update_layout(
        title='Spending Trend Over Time (2024-2025)',
        xaxis_title='Month/Year',
        yaxis_title='Amount Spent ($)',
        template='plotly_white',
        height=400
    )
    
    return {
        'bar_chart': json.dumps(bar_chart, cls=plotly.utils.PlotlyJSONEncoder),
        'line_chart': json.dumps(line_chart, cls=plotly.utils.PlotlyJSONEncoder)
    }

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    print("Upload request received")
    
    if 'file' not in request.files:
        print("No file in request")
        return jsonify({'error': 'No file selected'})
    
    file = request.files['file']
    print(f"File received: {file.filename}")
    
    if file.filename == '':
        print("Empty filename")
        return jsonify({'error': 'No file selected'})
    
    if file and allowed_file(file.filename):
        try:
            print("Reading file...")
            # Reset file pointer to beginning
            file.seek(0)
            
            # Read the CSV file from the uploaded file object
            df = pd.read_csv(file.stream)
            print(f"CSV read successfully: {df.shape}")
            
            # Check if dataframe is empty
            if df.empty:
                print("DataFrame is empty")
                return jsonify({'error': 'The uploaded CSV file appears to be empty'})
            
            # Show column info for debugging
            print(f"CSV columns found: {list(df.columns)}")
            print(f"Number of rows: {len(df)}")
            
            # Analyze the data
            result, error = analyze_doordash_data(df)
            
            if error:
                print(f"Analysis error: {error}")
                return jsonify({'error': error})
            
            print("Creating charts...")
            # Create charts
            charts = create_plotly_charts(result['monthly_spending'])
            
            print("Preparing table data...")
            # Prepare table data for display
            table_data = []
            big_back_months = []  # Track months with >$500 spending
            
            for index, row in result['summary_df'].iterrows():
                total_amount = row['Total Spent']
                table_data.append({
                    'month': str(index),
                    'total_spent': f"${total_amount:.2f}",
                    'top_restaurant': row['Top Restaurant']
                })
                
                # Check for BIG BACK BEHAVIOR (>$500)
                if total_amount > 500:
                    big_back_months.append({
                        'month': str(index),
                        'amount': f"${total_amount:.2f}"
                    })
            
            print("Returning successful response...")
            return jsonify({
                'success': True,
                'charts': charts,
                'table_data': table_data,
                'stats': result['stats'],
                'column_mapping': result['column_mapping'],
                'big_back_months': big_back_months  # Add this to response
            })
            
        except Exception as e:
            error_msg = f'Error processing file: {str(e)}'
            print(f"Exception in upload: {error_msg}")
            import traceback
            traceback.print_exc()
            return jsonify({'error': error_msg})
    
    print("Invalid file type")
    return jsonify({'error': 'Invalid file type. Please upload a CSV file.'})

@app.route('/download_pdf', methods=['POST'])
def download_pdf():
    try:
        data = request.json
        
        # Recreate the analysis for PDF generation
        # This is a simplified version - in production you'd want to cache this
        filename = "doordash_analysis_report.pdf"
        doc = SimpleDocTemplate(filename, pagesize=A4)
        elements = []
        
        # Add title and content (simplified for demo)
        styles = getSampleStyleSheet()
        title = Paragraph("DoorDash Spending Analysis Report", styles['Title'])
        elements.append(title)
        elements.append(Spacer(1, 20))
        
        # Add table data
        table_data = [['Month/Year', 'Total Spent', 'Top Restaurant']]
        for item in data['table_data']:
            table_data.append([item['month'], item['total_spent'], item['top_restaurant']])
        
        table = Table(table_data)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 14),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        elements.append(table)
        doc.build(elements)
        
        return send_file(filename, as_attachment=True, download_name=filename)
        
    except Exception as e:
        return jsonify({'error': f'Error generating PDF: {str(e)}'})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5001)