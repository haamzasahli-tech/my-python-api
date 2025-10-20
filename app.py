from flask import Flask, request, jsonify
import requests
from PIL import Image
from io import BytesIO
import fitz  # PyMuPDF

app = Flask(__name__)

@app.route('/analyze', methods=['POST'])
def analyze_file():
    data = request.get_json()
    if not data or 'url' not in data:
        return jsonify({"error": "URL is missing"}), 400
    
    file_url = data.get('url')
    
    try:
        response = requests.get(file_url)
        response.raise_for_status()
        file_content = response.content

        bleed_status = "Not Checked"
        spot_color_status = "Not Checked"
        resolution_status = "Not Checked"
        notes = ""
        MINIMUM_DPI = 300

        try:
            # First, try to open the file as a PDF
            pdf_doc = fitz.open(stream=file_content, filetype="pdf")
            page = pdf_doc[0]
            
            # --- Bleed Check ---
            if page.mediabox.width > page.cropbox.width or page.mediabox.height > page.cropbox.height:
                bleed_status = "Pass"
            else:
                bleed_status = "Fail"
            
            # --- Spot Color Check ---
            has_spot_colors = False
            for xref in range(1, pdf_doc.xref_length()):
                if "/Separation" in pdf_doc.xref_object(xref, compressed=True):
                    has_spot_colors = True
                    break
            spot_color_status = "Pass" if has_spot_colors else "Fail"

            # --- NEW: PDF Image Resolution Check ---
            lowest_dpi = float('inf')
            images = page.get_images(full=True)
            if not images:
                resolution_status = "N/A (No Images in PDF)"
            else:
                for img_info in images:
                    xref = img_info[0]
                    base_image = pdf_doc.extract_image(xref)
                    image_bytes = base_image["image"]
                    img = Image.open(BytesIO(image_bytes))
                    # PyMuPDF gives DPI directly
                    dpi_x, dpi_y = base_image['xres'], base_image['yres']
                    if dpi_x < lowest_dpi:
                        lowest_dpi = dpi_x

                if lowest_dpi < MINIMUM_DPI:
                    resolution_status = "Fail"
                else:
                    resolution_status = "Pass"
            
            notes = f"File analyzed as a PDF. Lowest image resolution found: {lowest_dpi} DPI."

        except Exception as pdf_error:
            # If it's not a valid PDF, try to open it as an image
            image = Image.open(BytesIO(file_content))
            dpi = image.info.get('dpi', (72, 72))
            resolution_dpi = dpi[0]

            if resolution_dpi >= MINIMUM_DPI:
                resolution_status = "Pass"
            else:
                resolution_status = "Fail"
            
            notes = f"File analyzed as an Image. Resolution is {resolution_dpi} DPI."
            bleed_status = "N/A (Image)"
            spot_color_status = "N/A (Image)"

        results = {
            "bleedCheck": bleed_status,
            "resolutionCheck": resolution_status,
            "spotColorCheck": spot_color_status,
            "notes": notes
        }
        return jsonify(results)

    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True)