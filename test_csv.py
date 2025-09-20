#!/usr/bin/env python3

import pandas as pd
import sys
import os

def test_csv_reading():
    """Test CSV reading with your existing file"""
    
    # Test with your existing CSV file
    csv_file = "consumer_order_details.csv"
    
    if not os.path.exists(csv_file):
        print(f"❌ Error: {csv_file} not found!")
        return False
    
    try:
        print(f"📄 Testing CSV file: {csv_file}")
        
        # Read the CSV
        df = pd.read_csv(csv_file)
        
        print(f"✅ Successfully read CSV!")
        print(f"📊 DataFrame shape: {df.shape}")
        print(f"📋 Columns: {list(df.columns)}")
        print(f"\n🔍 First 3 rows:")
        print(df.head(3))
        
        # Test column detection logic
        date_cols = [col for col in df.columns if any(keyword in col.lower() for keyword in ['date', 'time', 'created', 'order'])]
        amount_cols = [col for col in df.columns if any(keyword in col.lower() for keyword in ['amount', 'total', 'subtotal', 'price'])]
        restaurant_cols = [col for col in df.columns if any(keyword in col.lower() for keyword in ['store', 'restaurant', 'merchant', 'vendor'])]
        
        print(f"\n🎯 Column Detection:")
        print(f"   Date columns found: {date_cols}")
        print(f"   Amount columns found: {amount_cols}")
        print(f"   Restaurant columns found: {restaurant_cols}")
        
        if date_cols and amount_cols and restaurant_cols:
            print("✅ All required columns detected!")
            
            # Test data conversion
            date_col = date_cols[0]
            amount_col = amount_cols[0]
            restaurant_col = restaurant_cols[0]
            
            print(f"\n🔧 Testing data conversion:")
            print(f"   Using Date column: {date_col}")
            print(f"   Using Amount column: {amount_col}")
            print(f"   Using Restaurant column: {restaurant_col}")
            
            # Test date conversion
            try:
                df[date_col] = pd.to_datetime(df[date_col])
                print(f"   ✅ Date conversion successful")
            except Exception as e:
                print(f"   ❌ Date conversion failed: {e}")
                return False
            
            # Test amount conversion
            try:
                df[amount_col] = pd.to_numeric(df[amount_col], errors='coerce')
                print(f"   ✅ Amount conversion successful")
            except Exception as e:
                print(f"   ❌ Amount conversion failed: {e}")
                return False
            
            # Filter for 2024+
            df_filtered = df[df[date_col].dt.year >= 2024]
            print(f"   ✅ Filtered to 2024+: {len(df_filtered)} rows")
            
            if len(df_filtered) > 0:
                print("✅ Test passed! CSV should work with the web app!")
                return True
            else:
                print("⚠️  No data from 2024 onwards found")
                return False
        else:
            print("❌ Missing required columns!")
            print("   Your CSV needs columns containing:")
            print("   - Date/time information")
            print("   - Amount/price information") 
            print("   - Restaurant/store information")
            return False
            
    except Exception as e:
        print(f"❌ Error reading CSV: {e}")
        return False

if __name__ == "__main__":
    print("🧪 CSV Reading Test\n" + "="*50)
    success = test_csv_reading()
    print("\n" + "="*50)
    if success:
        print("🎉 Test completed successfully!")
    else:
        print("💥 Test failed - check the issues above")