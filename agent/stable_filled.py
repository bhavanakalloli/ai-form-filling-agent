import os
import re
import random
from datetime import datetime, timedelta
import aspose.pdf as ap

# Input and output file paths
path_infile = "viewDocument.pdf"
path_outfile = "success_filled.pdf"

def parse_fields_from_file(fields_file_path):
    """Parse the fields.txt file to extract field names and their types"""
    text_fields = []
    checkbox_fields = []
    
    with open(fields_file_path, 'r', encoding='utf-8') as file:
        content = file.read()
    
    # Extract field information using regex
    field_pattern = r'• ([A-Z_\.0-9\[\]]+).*?Type: (Text|CheckBox)'
    matches = re.findall(field_pattern, content, re.DOTALL)
    
    for field_name, field_type in matches:
        if field_type == 'Text':
            text_fields.append(field_name)
        elif field_type == 'CheckBox':
            checkbox_fields.append(field_name)
    
    return text_fields, checkbox_fields

def generate_sample_data():
    """Generate sample data for different types of fields"""
    
    # Sample data generators
    first_names = ["John", "Jane", "Michael", "Sarah", "David", "Lisa", "Robert", "Emily"]
    last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis"]
    cities = ["New York", "Los Angeles", "Chicago", "Houston", "Phoenix", "Philadelphia", "San Antonio", "San Diego"]
    states = ["NY", "CA", "TX", "FL", "IL", "PA", "OH", "GA", "NC", "MI"]
    
    # Generate random date in the past year
    def random_date():
        start_date = datetime.now() - timedelta(days=365)
        end_date = datetime.now()
        time_between = end_date - start_date
        days_between = time_between.days
        random_days = random.randrange(days_between)
        return (start_date + timedelta(days=random_days)).strftime("%m/%d/%Y")
    
    # Generate random SSN
    def random_ssn():
        return f"{random.randint(100,999)}-{random.randint(10,99)}-{random.randint(1000,9999)}"
    
    # Generate random phone
    def random_phone():
        return f"({random.randint(100,999)}) {random.randint(100,999)}-{random.randint(1000,9999)}"
    
    # Generate random email
    def random_email(first_name, last_name):
        domains = ["gmail.com", "yahoo.com", "hotmail.com", "outlook.com"]
        return f"{first_name.lower()}.{last_name.lower()}@{random.choice(domains)}"
    
    # Generate random address
    def random_address():
        return f"{random.randint(100,9999)} {random.choice(['Main St', 'Oak Ave', 'Park Rd', 'First St', 'Second Ave'])}"
    
    # Generate random zip
    def random_zip():
        return f"{random.randint(10000,99999)}"
    
    # Generate random contract number
    def random_contract():
        return f"CNT{random.randint(100000,999999)}"
    
    # Generate random dollar amount
    def random_amount():
        return f"{random.randint(1000,50000)}"
    
    # Generate random percentage
    def random_percentage():
        return f"{random.randint(1,25)}"
    
    # Generate random routing number
    def random_routing():
        return f"{random.randint(100000000,999999999)}"
    
    # Generate random account number
    def random_account():
        return f"{random.randint(1000000000,9999999999)}"
    
    first_name = random.choice(first_names)
    last_name = random.choice(last_names)
    
    return {
        'first_name': first_name,
        'last_name': last_name,
        'full_name': f"{first_name} {last_name}",
        'address': random_address(),
        'city': random.choice(cities),
        'state': random.choice(states),
        'zip': random_zip(),
        'phone': random_phone(),
        'email': random_email(first_name, last_name),
        'ssn': random_ssn(),
        'date': random_date(),
        'contract_number': random_contract(),
        'amount': random_amount(),
        'percentage': random_percentage(),
        'routing_number': random_routing(),
        'account_number': random_account(),
        'year': str(datetime.now().year),
        'institution_name': random.choice(["Chase Bank", "Bank of America", "Wells Fargo", "Citibank", "Capital One"])
    }

def get_field_value(field_name, sample_data):
    """Return appropriate sample value based on field name"""
    field_lower = field_name.lower()
    
    # Name fields
    if 'first_name' in field_lower and 'full' not in field_lower:
        return sample_data['first_name']
    elif 'last_name' in field_lower:
        return sample_data['last_name']
    elif 'full_name' in field_lower or 'signature_full_name' in field_lower:
        return sample_data['full_name']
    
    # Address fields
    elif 'address' in field_lower:
        return sample_data['address']
    elif 'city' in field_lower:
        return sample_data['city']
    elif 'state' in field_lower:
        return sample_data['state']
    elif 'zip' in field_lower:
        return sample_data['zip']
    
    # Contact fields
    elif 'phone' in field_lower:
        return sample_data['phone']
    elif 'email' in field_lower:
        return sample_data['email']
    
    # Contract/Account fields (check these before SSN to avoid conflicts)
    elif 'contract' in field_lower:
        return sample_data['contract_number']
    elif 'routing' in field_lower or ('aba' in field_lower and 'routing' in field_lower):
        return sample_data['routing_number']
    elif 'account_number' in field_lower:
        return sample_data['account_number']
    elif 'institution' in field_lower or 'bank' in field_lower:
        return sample_data['institution_name']
    
    # SSN/TIN fields (moved after routing to avoid conflicts)
    elif 'ssn' in field_lower or 'tin' in field_lower:
        return sample_data['ssn']
    
    # Date fields
    elif 'date' in field_lower or 'dob' in field_lower:
        return sample_data['date']
    elif 'amount' in field_lower or 'balance' in field_lower:
        return sample_data['amount']
    elif 'percent' in field_lower or 'tax' in field_lower:
        return sample_data['percentage']
    elif 'year' in field_lower:
        return sample_data['year']
    elif 'children' in field_lower:
        return str(random.randint(0, 5))
    
    # Special form fields (f1_XX)
    elif field_name.startswith('topmostSubform'):
        if 'f1_01' in field_name:
            return sample_data['first_name']
        elif 'f1_02' in field_name:
            return sample_data['last_name']
        elif 'f1_03' in field_name:
            return sample_data['address']
        elif 'f1_04' in field_name:
            return f"{sample_data['city']}, {sample_data['state']} {sample_data['zip']}"
        elif 'f1_05' in field_name:
            return sample_data['ssn']
        else:
            return "Sample Data"
    
    # Default values for unrecognized fields
    else:
        return "Sample Data"

def main():
    # Parse fields from the fields.txt file
    try:
        text_fields, checkbox_fields = parse_fields_from_file("fields.txt")
        print(f"Found {len(text_fields)} text fields and {len(checkbox_fields)} checkbox fields")
    except FileNotFoundError:
        print("fields.txt file not found. Using basic field set.")
        text_fields = ["OWNER.FIRST_NAME", "OWNER.LAST_NAME", "OWNER.CITY", "OWNER.STATE"]
        checkbox_fields = []
    
    # Generate sample data
    sample_data = generate_sample_data()
    print(f"Generated sample data for: {sample_data['full_name']}")
    
    # Create a Form object from the input PDF file
    try:
        form = ap.facades.Form(path_infile)
        print(f"Successfully loaded PDF: {path_infile}")
    except Exception as e:
        print(f"Error loading PDF: {e}")
        return
    
    # Get all available field names from the PDF
    available_fields = form.field_names
    print(f"PDF contains {len(available_fields)} total fields")
    
    # Fill text fields
    filled_text_count = 0
    for field_name in text_fields:
        if field_name in available_fields:
            try:
                value = get_field_value(field_name, sample_data)
                form.fill_field(field_name, value)
                filled_text_count += 1
                print(f"Filled text field '{field_name}' with '{value}'")
            except Exception as e:
                print(f"Error filling text field '{field_name}': {e}")
    
    # Fill checkbox fields (check ALL of them)
    filled_checkbox_count = 0
    for field_name in checkbox_fields:
        if field_name in available_fields:
            try:
                # Try different checkbox values that might work
                checkbox_values = ["Yes", "1", "True", "On", "Checked", "X", "x", "✓", "checked"]
                checkbox_filled = False
                for value in checkbox_values:
                    try:
                        form.fill_field(field_name, value)
                        filled_checkbox_count += 1
                        print(f"Checked checkbox field '{field_name}' with value '{value}'")
                        checkbox_filled = True
                        break
                    except:
                        continue
                
                if not checkbox_filled:
                    print(f"Could not check checkbox field '{field_name}' - tried all values")
            except Exception as e:
                print(f"Error checking checkbox field '{field_name}': {e}")
    
    # Try to fill any remaining fields that weren't in our parsed list
    remaining_filled = 0
    for field_name in available_fields:
        if field_name not in text_fields and field_name not in checkbox_fields:
            try:
                # Try to fill as text field first
                value = get_field_value(field_name, sample_data)
                form.fill_field(field_name, value)
                remaining_filled += 1
                print(f"Filled additional field '{field_name}' with '{value}'")
            except:
                try:
                    # If text fails, try as checkbox
                    if random.choice([True, False]):
                        form.fill_field(field_name, "Yes")
                        remaining_filled += 1
                        print(f"Checked additional checkbox '{field_name}'")
                except:
                    print(f"Could not fill field '{field_name}'")
    
    # Save the modified form to the output PDF file
    try:
        form.save(path_outfile)
        print(f"\n=== SUMMARY ===")
        print(f"Successfully filled {filled_text_count} text fields")
        print(f"Successfully checked {filled_checkbox_count} checkbox fields") 
        print(f"Successfully filled {remaining_filled} additional fields")
        print(f"Total fields processed: {filled_text_count + filled_checkbox_count + remaining_filled}")
        print(f"PDF saved as: {path_outfile}")
    except Exception as e:
        print(f"Error saving PDF: {e}")

if __name__ == "__main__":
    main()
