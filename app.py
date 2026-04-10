import os
import asyncio
import aiohttp
from flask import Flask, request, jsonify, render_template
import logging
from werkzeug.utils import secure_filename
from utils.extractor import extract_resumes_from_zip
from utils.llm import extract_info, get_embedding, generate_explanation
from utils.scorer import score_and_rank_resumes

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 32 * 1024 * 1024 # 32MB max zip size
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
logging.basicConfig(level=logging.INFO)

@app.route('/')
def index():
    return render_template('index.html')

async def process_resume(resume, jd_info, jd_embedding, session):
    try:
        logging.info(f"Processing candidate: {resume['filename']}")
        
        # 1. Parse Resume
        resume_info = await extract_info(resume['text'], session=session)
        
        # 2. Get Embedding (Context limited to protect local model)
        resume_embedding = await get_embedding(resume_info.get('experience', '') + ' ' + resume_info.get('role', '') + ' ' + resume_info.get('education', ''), session=session)
        if not resume_embedding:
            resume_embedding = await get_embedding(resume['text'][:4000], session=session) # Fallback flat text if LLM failed
        
        # 3. Score
        score_data = score_and_rank_resumes(jd_info, jd_embedding, resume_info, resume_embedding)
        
        # 4. Generate Explanation
        explanation = await generate_explanation(jd_info, resume_info, score_data['score'], session=session)
        
        return {
            "resume_name": resume['filename'],
            "score": round(score_data['score'], 4),
            "matched_skills": score_data['matched_skills'],
            "missing_skills": score_data['missing_skills'],
            "explanation": explanation
        }
    except Exception as e:
        logging.error(f"Error processing {resume['filename']}: {e}")
        return None

@app.route('/upload', methods=['POST'])
async def upload():
    if 'jd' not in request.form or 'resumes' not in request.files:
        return jsonify({"error": "Missing JD or resumes"}), 400
    
    jd_text = request.form['jd']
    zip_file = request.files['resumes']
    
    if len(jd_text.strip()) == 0:
        return jsonify({"error": "Empty Job Description"}), 400
        
    if zip_file.filename == '':
        return jsonify({"error": "No selected file"}), 400
        
    if not zip_file.filename.endswith('.zip'):
        return jsonify({"error": "Only ZIP files are allowed"}), 400

    zip_path = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(zip_file.filename))
    zip_file.save(zip_path)
    
    try:
        # Extract files from ZIP
        resumes_data = extract_resumes_from_zip(zip_path)
        if not resumes_data:
            return jsonify({"error": "No valid resumes (.pdf, .docx) found in ZIP"}), 400
            
        logging.info(f"Extracted {len(resumes_data)} resumes. Parsing JD...")
        
        async with aiohttp.ClientSession() as session:
            # Parse JD
            jd_info, jd_embedding = await asyncio.gather(
                extract_info(jd_text, session=session),
                get_embedding(jd_text, session=session)
            )
            
            tasks = [process_resume(resume, jd_info, jd_embedding, session) for resume in resumes_data]
            results_with_nones = await asyncio.gather(*tasks)
            
        results = [r for r in results_with_nones if r is not None]
                
        # Return all candidates ranked highest to lowest
        results.sort(key=lambda x: x['score'], reverse=True)
        
        for idx, res in enumerate(results):
            res['rank'] = idx + 1
            
        return jsonify(results)
        
    except Exception as e:
        logging.error(f"Upload error: {e}")
        return jsonify({"error": "Internal server error during processing"}), 500
    finally:
        if os.path.exists(zip_path):
            os.remove(zip_path)

if __name__ == '__main__':
    app.run(debug=True, port=5000)
