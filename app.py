import os
from flask import Flask, request, jsonify, render_template
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import ollama
app = Flask(__name__, template_folder='templates', static_folder='templates', static_url_path='')
CORS(app)
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:jagadeesh@localhost:5432/crop_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JWT_SECRET_KEY'] = 'super-secret-farming-key-change-this-in-production'
db = SQLAlchemy(app)
jwt = JWTManager(app)
class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class CropPlan(db.Model):
    __tablename__ = 'crop_plans'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    current_crop = db.Column(db.String(100), nullable=False)
    previous_crop = db.Column(db.String(100))
    soil_type = db.Column(db.String(100), nullable=False)
    water_availability = db.Column(db.String(100))
    season = db.Column(db.String(50))
    village = db.Column(db.String(100))
    state = db.Column(db.String(100))
    land_size = db.Column(db.Float)
    ai_insights = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

@app.route('/')
def home():
    try:
        return open(os.path.join(app.root_path, 'templates', 'index.html'), encoding='utf-8').read()
    except Exception:
        return render_template('index.html')

@app.route('/login')
def login_page():
    try:
        return open(os.path.join(app.root_path, 'templates', 'login.html'), encoding='utf-8').read()
    except Exception:
        return render_template('login.html')

@app.route('/dashboard')
def dashboard_page():
    try:
        return open(os.path.join(app.root_path, 'templates', 'dashboard.html'), encoding='utf-8').read()
    except Exception:
        return render_template('dashboard.html')

@app.route('/planner')
def planner_page():
    try:
        return open(os.path.join(app.root_path, 'templates', 'planner.html'), encoding='utf-8').read()
    except Exception:
        return render_template('planner.html')


@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.get_json()
    if not data or not data.get('username') or not data.get('password'):
        return jsonify({"error": "Missing username or password"}), 400
    
    if User.query.filter_by(username=data['username']).first():
        return jsonify({"error": "Farmer profile already exists"}), 400
    
    new_user = User(username=data['username'])
    new_user.set_password(data['password'])
    db.session.add(new_user)
    db.session.commit()
    return jsonify({"message": "Farmer registered successfully"}), 201

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.get_json()
    user = User.query.filter_by(username=data.get('username')).first()
    if user and user.check_password(data.get('password')):
        access_token = create_access_token(identity=str(user.id))
        return jsonify({"token": access_token, "username": user.username}), 200
    return jsonify({"error": "Invalid credentials"}), 401

@app.route('/api/planner/predict', methods=['POST'])
@jwt_required()
def analyze_and_predict():
    user_id = get_jwt_identity()
    data = request.get_json() or {}
    

    user_lang = data.get('language', 'en')
    
    
    lang_directives = {
        "en": "Return the answer in English only and use this exact structured format only:\n\nINPUT SUMMARY:\n- Current Crop: ...\n- Previous Crop: ...\n- Soil Type: ...\n- Water Availability: ...\n- Season: ...\n- Fertilizer Usage: ...\n- Village: ...\n- District/State: ...\n- Land Size: ... acres\n\nRECOMMENDATION:\n- Recommended Next Crop: ...\n- Why This Crop: ...\n- Suitability Notes: ...\n\nREASONING:\n- Point 1: ...\n- Point 2: ...\n- Point 3: ...\n\nKeep the response concise, practical, and directly based on the provided inputs.",
        "te": "తెలుగు భాషలో మాత్రమే సమాధానం ఇవ్వండి. ఇంగ్లీష్ పదాలు, ఇంగ్లీష్ శీర్షికలు లేదా ఇంగ్లీష్ బుల్లెట్లు వాడకండి. కేవలం ఈ ఖచ్చితమైన నిర్మాణంలో మాత్రమే సమాధానం ఇవ్వండి:\n\nఇన్పుట్ సారాంశం:\n- ప్రస్తుత పంట: ...\n- ముందరి పంట: ...\n- నేల రకం: ...\n- నీటి లభ్యత: ...\n- సీజన్: ...\n- ఎరువుల వినియోగం: ...\n- గ్రామం: ...\n- జిల్లా/రాష్ట్రం: ...\n- భూమి విస్తీర్ణం: ... ఎకరాలు\n\nసిఫార్సు:\n- సిఫార్సు చేసిన తదుపరి పంట: ...\n- ఈ పంట ఎందుకు: ...\n- అనుకూలత గమనికలు: ...\n\nకారణం:\n- అంశం 1: ...\n- అంశం 2: ...\n- అంశం 3: ...\n\nసమాధానం సంక్షిప్తంగా, ప్రాక్టికల్‌గా, ఇచ్చిన ఇన్పుట్‌ల ఆధారంగా ఉండాలి."
    }
    selected_output_format = lang_directives.get(user_lang, lang_directives['en'])

    
    previous_crop = data.get('previous_crop', 'Unknown')
    current_crop = data.get('current_crop', 'Unknown')
    land_size = data.get('land_size', '0')
    village = data.get('village', 'Unknown')
    fertilizer_usage = data.get('fertilizer_usage', 'Unknown')
    water_availability = data.get('water_availability', 'Unknown')
    district = data.get('state', 'Unknown') 
    season = data.get('season', 'Unknown')
    soil_type = data.get('soil_type', 'Unknown')

   
    prompt = f"""
You are an expert AI agronomist specializing in Indian tropical agriculture, specifically Andhra Pradesh.

Follow these scientific constraints:
1. Never recommend a legume crop if the previous crop was also a legume.
2. Match the crop to the region, soil, and humidity conditions.
3. Match the crop to the water availability input.
4. Keep the reasoning practical and scientifically grounded.
5. Output language must exactly match the selected language. If Telugu is selected, write everything in Telugu only.

Farmer Inputs:
- Current Crop: {current_crop}
- Previous Crop: {previous_crop}
- Land Size: {land_size} acres
- Village: {village}
- Fertilizer Usage: {fertilizer_usage}
- Water Availability: {water_availability}
- District/State: {district}
- Season: {season}
- Soil Type: {soil_type}

Use the language format below:
{selected_output_format}
"""

    try:
        response = ollama.chat(
            model="llama3.2:3b",
            messages=[
                {"role": "system", "content": "You are a professional smart farming AI advisor who communicates clearly."},
                {"role": "user", "content": prompt}
            ],
            options={"temperature": 0.2, "max_tokens": 350}
        )
        ai_advice = response.get("message", {}).get("content", "").strip()
        
    except Exception as e:
        ai_advice = f"Local processing error: {str(e)}"

    
    plan = CropPlan(
        user_id=int(user_id),
        current_crop=current_crop,
        previous_crop=previous_crop,
        soil_type=soil_type,
        water_availability=water_availability,
        season=season,
        village=village,
        state=district,
        land_size=float(land_size if land_size else 0.0),
        ai_insights=ai_advice
    )
    db.session.add(plan)
    db.session.commit()

    return jsonify({"status": "success", "recommendations": ai_advice}), 200

@app.route('/api/dashboard/history', methods=['GET'])
@jwt_required()
def get_history():
    user_id = get_jwt_identity()
    plans = CropPlan.query.filter_by(user_id=int(user_id)).order_by(CropPlan.created_at.desc()).all()
    history = []
    for p in plans:
        history.append({
            "date": p.created_at.strftime('%Y-%m-%d %H:%M'),
            "crop": p.current_crop,
            "soil": p.soil_type,
            "insights": p.ai_insights
        })
    return jsonify({"history": history}), 200


@app.route('/_debug_template_info')
def debug_template_info():
    return jsonify({
        'root_path': app.root_path,
        'template_folder': app.template_folder,
        'templates_dir_exists': os.path.exists(os.path.join(app.root_path, app.template_folder))
    })

if __name__ == '__main__':
    with app.app_context():
        db.create_all() 
    app.run(debug=True, port=5000)