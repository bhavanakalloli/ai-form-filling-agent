import aspose.pdf as ap
import fitz  # PyMuPDF
import re

def get_aspose_field_names(pdf_path):
    """
    Extract internal field names using Aspose.PDF
    """
    field_names = []
    
    try:
        # Method 1: Using facades.Form (most reliable for field names)
        form_facade = ap.facades.Form(pdf_path)
        facade_fields = form_facade.field_names
        field_names.extend(facade_fields)
        print(f"Aspose facades found {len(facade_fields)} fields")
    except Exception as e:
        print(f"Aspose facades method failed: {e}")
    
    try:
        # Method 2: Direct form access
        pdf_document = ap.Document(pdf_path)
        form = pdf_document.form
        for field_obj in form:
            field_name = getattr(field_obj, "full_name", getattr(field_obj, "name", None))
            if field_name and field_name not in field_names:
                field_names.append(field_name)
        print(f"Aspose direct form access found {len(form)} additional fields")
    except Exception as e:
        print(f"Aspose direct form method failed: {e}")
    
    return field_names

def find_field_context_with_pymupdf(pdf_path, field_positions):
    """
    Use PyMuPDF to find sections and labels for fields based on their positions
    """
    doc = fitz.open(pdf_path)
    field_contexts = {}
    
    for page_num in range(doc.page_count):
        page = doc[page_num]
        
        # Get all text with positioning
        text_dict = page.get_text("dict")
        
        # Find section headers on this page
        sections_on_page = []
        for block in text_dict["blocks"]:
            if "lines" not in block:
                continue
            for line in block["lines"]:
                for span in line["spans"]:
                    text = span["text"].strip()
                    # Look for numbered sections
                    if re.match(r'^\d+\.\s+[A-Z]', text):
                        sections_on_page.append({
                            'text': text,
                            'y_pos': span["bbox"][1],
                            'page': page_num + 1
                        })
        
        # Sort sections by vertical position
        sections_on_page.sort(key=lambda x: x['y_pos'])
        
        # Store page sections for reference
        field_contexts[f'page_{page_num + 1}_sections'] = sections_on_page
    
    doc.close()
    return field_contexts

def get_pymupdf_widget_info(pdf_path):
    """
    Get form widget information using PyMuPDF including positions and types
    """
    doc = fitz.open(pdf_path)
    widget_info = []
    
    for page_num in range(doc.page_count):
        page = doc[page_num]
        widgets = page.widgets()
        
        for widget in widgets:
            widget_data = {
                'field_name': widget.field_name,
                'field_type': widget.field_type_string,
                'rect': widget.rect,
                'page': page_num + 1,
                'section': None,
                'label': None
            }
            
            # Find nearby text for labels and sections
            widget_data = find_nearby_text(page, widget, widget_data)
            widget_info.append(widget_data)
    
    doc.close()
    return widget_info

def find_nearby_text(page, widget, widget_data):
    """
    Find section and label text near a widget
    """
    text_dict = page.get_text("dict")
    widget_rect = widget.rect
    
    section_candidates = []
    label_candidates = []
    
    for block in text_dict["blocks"]:
        if "lines" not in block:
            continue
        
        for line in block["lines"]:
            for span in line["spans"]:
                text = span["text"].strip()
                if not text:
                    continue
                
                span_bbox = span["bbox"]
                span_rect = fitz.Rect(span_bbox)
                
                # Calculate distances
                vertical_distance = abs(span_rect.y1 - widget_rect.y0)
                horizontal_distance = abs(span_rect.x0 - widget_rect.x0)
                
                # Look for section headers (numbered sections)
                if re.match(r'^\d+\.\s+', text):
                    # Sections should be above the widget
                    if span_rect.y1 < widget_rect.y0 and vertical_distance < 200:
                        section_candidates.append((vertical_distance, text))
                
                # Look for field labels (close text)
                elif vertical_distance < 25 and horizontal_distance < 150:
                    # Clean label text
                    clean_text = text.replace(':', '').strip()
                    if len(clean_text) > 1 and not clean_text.startswith('$'):
                        label_candidates.append((vertical_distance + horizontal_distance * 0.1, clean_text))
    
    # Choose closest section
    if section_candidates:
        section_candidates.sort()
        widget_data['section'] = section_candidates[0][1]
    
    # Choose closest label
    if label_candidates:
        label_candidates.sort()
        widget_data['label'] = label_candidates[0][1]
    
    return widget_data

def combine_field_data(aspose_fields, pymupdf_widgets):
    """
    Combine Aspose field names with PyMuPDF context information
    """
    combined_data = {}
    
    # Create a mapping of PyMuPDF widgets by field name
    widget_map = {w['field_name']: w for w in pymupdf_widgets if w['field_name']}
    
    print(f"\n=== COMBINED FIELD ANALYSIS ===")
    print(f"Aspose found: {len(aspose_fields)} field names")
    print(f"PyMuPDF found: {len(pymupdf_widgets)} widgets")
    
    # Process each Aspose field
    for field_name in aspose_fields:
        if not field_name or field_name == "topmostSubform[0]":
            continue
            
        field_info = {
            'internal_name': field_name,
            'section': None,
            'label': None,
            'type': None,
            'page': None
        }
        
        # Try to find matching PyMuPDF widget
        if field_name in widget_map:
            widget = widget_map[field_name]
            field_info.update({
                'section': widget['section'],
                'label': widget['label'],
                'type': widget['field_type'],
                'page': widget['page']
            })
        
        combined_data[field_name] = field_info
    
    # Add any PyMuPDF widgets that weren't in Aspose results
    for widget in pymupdf_widgets:
        field_name = widget['field_name']
        if field_name and field_name not in combined_data:
            combined_data[field_name] = {
                'internal_name': field_name,
                'section': widget['section'],
                'label': widget['label'],
                'type': widget['field_type'],
                'page': widget['page']
            }
    
    return combined_data

def print_organized_results(combined_data):
    """
    Print results organized by sections
    """
    # Group by sections
    sections = {}
    no_section = []
    
    for field_name, info in combined_data.items():
        section = info['section']
        if section:
            if section not in sections:
                sections[section] = []
            sections[section].append((field_name, info))
        else:
            no_section.append((field_name, info))
    
    print(f"\n{'='*70}")
    print("PDF FORM FIELDS ORGANIZED BY SECTIONS")
    print(f"{'='*70}")
    
    # Print sections in order
    for section_name in sorted(sections.keys()):
        print(f"\n[{section_name}]")
        print("-" * len(f"[{section_name}]"))
        
        for field_name, info in sections[section_name]:
            print(f"  • {field_name}")
            if info['label']:
                print(f"    Label: {info['label']}")
            if info['type']:
                print(f"    Type: {info['type']}")
            if info['page']:
                print(f"    Page: {info['page']}")
            print()
    
    # Print fields without clear sections
    if no_section:
        print(f"\n[OTHER FIELDS]")
        print("-" * 15)
        for field_name, info in no_section:
            print(f"  • {field_name}")
            if info['label']:
                print(f"    Label: {info['label']}")
            if info['type']:
                print(f"    Type: {info['type']}")
            if info['page']:
                print(f"    Page: {info['page']}")
            print()

def main():
    pdf_file = "viewDocument.pdf"
    
    print("=== HYBRID PDF FIELD EXTRACTION ===")
    print("Using Aspose.PDF for field names + PyMuPDF for context")
    
    try:
        # Step 1: Get field names from Aspose
        print(f"\nStep 1: Extracting field names with Aspose...")
        aspose_fields = get_aspose_field_names(pdf_file)
        
        # Step 2: Get widget context from PyMuPDF
        print(f"\nStep 2: Extracting field context with PyMuPDF...")
        pymupdf_widgets = get_pymupdf_widget_info(pdf_file)
        
        # Step 3: Combine the data
        print(f"\nStep 3: Combining data from both sources...")
        combined_data = combine_field_data(aspose_fields, pymupdf_widgets)
        
        # Step 4: Print organized results
        print_organized_results(combined_data)
        
        # Summary
        print(f"\nSUMMARY:")
        print(f"Total fields found: {len(combined_data)}")
        print(f"Fields with sections: {len([f for f in combined_data.values() if f['section']])}")
        print(f"Fields with labels: {len([f for f in combined_data.values() if f['label']])}")
        
    except Exception as e:
        print(f"Error: {e}")
        print("Make sure both libraries are installed:")
        print("pip install aspose-pdf")
        print("pip install PyMuPDF")

if __name__ == "__main__":
    main()