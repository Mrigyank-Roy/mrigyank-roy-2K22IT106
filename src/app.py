import os
from flask import Flask, request, jsonify
from sqlalchemy import func, desc, asc

# 1. Import db and models from our new database.py file
from database import db, Student, Recognition, Endorsement

# --- Configuration ---
basedir = os.path.abspath(os.path.dirname(__file__))

# 2. Create the Flask app instance
app = Flask(__name__)

# 3. Configure the app
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'boostly.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JSON_SORT_KEYS'] = False

# 4. Connect the db object to our app
db.init_app(app)

# --- API Endpoints ---


@app.route('/students', methods=['POST'])
def create_student():
    """
    Creates a new student.
    JSON Body: {"name": "Student Name"}
    """
    data = request.get_json()
    if not data or 'name' not in data or not data['name'].strip():
        return jsonify({"error": "Missing or empty 'name' in request body"}), 400

    student_name = data['name'].strip()

    if Student.query.filter_by(name=student_name).first():
        return jsonify({"error": f"Student with name '{student_name}' already exists"}), 409

    new_student = Student(
        name=student_name,
        redeemable_balance=0,
        sending_balance=100,
        monthly_spent=0,
        last_reset=date.today()
    )
    
    db.session.add(new_student)
    db.session.commit()
    
    return jsonify({
        "message": "Student created successfully",
        "student": new_student.to_dict()
    }), 201

@app.route('/students/<int:student_id>', methods=['GET'])
def get_student(student_id):
    """
    Helper endpoint to get a single student's details,
    including their current balance and stats.
    """
    student = Student.query.get(student_id)
    if not student:
        return jsonify({"error": "Student not found"}), 404
    
    student.check_and_apply_reset()
    db.session.commit() 

    total_recognitions_received = db.session.query(func.count(Recognition.id)) \
        .filter(Recognition.recipient_id == student_id) \
        .scalar() or 0

    total_endorsements_received = db.session.query(func.count(Endorsement.id)) \
        .join(Recognition, Endorsement.recognition_id == Recognition.id) \
        .filter(Recognition.recipient_id == student_id) \
        .scalar() or 0

    student_data = student.to_dict()
    student_data['total_recognitions_received'] = total_recognitions_received
    student_data['total_endorsements_received'] = total_endorsements_received

    return jsonify(student_data), 200


@app.route('/recognize', methods=['POST'])
def create_recognition():
    """
    Allows one student to recognize another and transfer credits.
    JSON Body: {
        "sender_id": 1,
        "recipient_id": 2,
        "amount": 10,
        "message": "Great job!"
    }
    """
    data = request.get_json()
    required_fields = ['sender_id', 'recipient_id', 'amount']
    
    if not data or not all(field in data for field in required_fields):
        return jsonify({"error": "Missing fields. Required: sender_id, recipient_id, amount"}), 400

    sender_id = data.get('sender_id')
    recipient_id = data.get('recipient_id')
    amount = data.get('amount')
    message = data.get('message', None)

    if sender_id == recipient_id:
        return jsonify({"error": "Self-recognition is not allowed"}), 400

    if not isinstance(amount, int) or amount <= 0:
        return jsonify({"error": "Amount must be a positive integer"}), 400

    sender = Student.query.get(sender_id)
    recipient = Student.query.get(recipient_id)

    if not sender:
        return jsonify({"error": "Sender not found"}), 404
    if not recipient:
        return jsonify({"error": "Recipient not found"}), 404

    sender.check_and_apply_reset()
    
    if sender.sending_balance < amount:
        return jsonify({
            "error": "Insufficient sending balance",
            "current_sending_balance": sender.sending_balance
        }), 400

    if (sender.monthly_spent + amount) > 100:
        return jsonify({
            "error": "Monthly sending limit exceeded",
            "current_monthly_spent": sender.monthly_spent,
            "remaining_monthly_limit": 100 - sender.monthly_spent
        }), 400

    sender.sending_balance -= amount
    sender.monthly_spent += amount
    recipient.redeemable_balance += amount

    new_recognition = Recognition(
        sender_id=sender_id,
        recipient_id=recipient_id,
        amount=amount,
        message=message
    )

    db.session.add(new_recognition)
    db.session.commit() 

    return jsonify({
        "message": "Recognition created successfully",
        "recognition": new_recognition.to_dict()
    }), 201


@app.route('/recognitions/<int:recognition_id>/endorse', methods=['POST'])
def endorse_recognition(recognition_id):
    """
    Enables a student to endorse an existing recognition.
    JSON Body: {"endorser_id": 3}
    """
    data = request.get_json()
    if not data or 'endorser_id' not in data:
        return jsonify({"error": "Missing 'endorser_id' in request body"}), 400
        
    endorser_id = data.get('endorser_id')

    endorser = Student.query.get(endorser_id)
    if not endorser:
        return jsonify({"error": "Endorser (student) not found"}), 404

    recognition = Recognition.query.get(recognition_id)
    if not recognition:
        return jsonify({"error": "Recognition not found"}), 404
        
    existing_endorsement = Endorsement.query.filter_by(
        recognition_id=recognition_id, 
        endorser_id=endorser_id
    ).first()
    
    if existing_endorsement:
        return jsonify({"error": "You have already endorsed this recognition"}), 409

    new_endorsement = Endorsement(
        recognition_id=recognition_id,
        endorser_id=endorser_id
    )
    
    db.session.add(new_endorsement)
    db.session.commit()
    
    return jsonify({
        "message": "Endorsement successful",
        "recognition_id": recognition_id,
        "endorser_id": endorser_id,
        "new_total_endorsements": recognition.endorsement_count
    }), 201


@app.route('/redeem', methods=['POST'])
def redeem_credits():
    """
    Lets a student redeem their received credits.
    JSON Body: {"student_id": 2, "amount_to_redeem": 50}
    """
    data = request.get_json()
    if not data or 'student_id' not in data or 'amount_to_redeem' not in data:
        return jsonify({"error": "Missing fields. Required: student_id, amount_to_redeem"}), 400

    student_id = data.get('student_id')
    amount_to_redeem = data.get('amount_to_redeem')

    if not isinstance(amount_to_redeem, int) or amount_to_redeem <= 0:
        return jsonify({"error": "Amount to redeem must be a positive integer"}), 400
        
    student = Student.query.get(student_id)
    if not student:
        return jsonify({"error": "Student not found"}), 404

    if student.redeemable_balance < amount_to_redeem:
        return jsonify({
            "error": "Insufficient redeemable balance",
            "current_redeemable_balance": student.redeemable_balance
        }), 400
        
    voucher_value = amount_to_redeem * 5
    student.redeemable_balance -= amount_to_redeem
    
    db.session.commit()
    
    return jsonify({
        "message": "Redemption successful",
        "student_id": student_id,
        "credits_redeemed": amount_to_redeem,
        "voucher_value_inr": voucher_value,
        "new_redeemable_balance": student.redeemable_balance
    }), 200


# --- Step-Up Challenge: Leaderboard ---

@app.route('/leaderboard', methods=['GET'])
def get_leaderboard():
    """
    Returns a leaderboard of top recipients.
    Query Param: ?limit=10 (default is 10)
    """
    try:
        limit = int(request.args.get('limit', 10))
    except ValueError:
        return jsonify({"error": "Limit parameter must be an integer"}), 400
    
    if limit <= 0:
        return jsonify({"error": "Limit must be a positive integer"}), 400

    recognitions_count_sub = db.session.query(
        Recognition.recipient_id,
        func.count(Recognition.id).label('total_recognitions')
    ).group_by(Recognition.recipient_id).subquery()

    endorsements_count_sub = db.session.query(
        Recognition.recipient_id,
        func.count(Endorsement.id).label('total_endorsements')
    ).join(Endorsement, Endorsement.recognition_id == Recognition.id
    ).group_by(Recognition.recipient_id).subquery()

    leaderboard_query = db.session.query(
        Student.id.label('student_id'),
        Student.name.label('student_name'),
        Student.redeemable_balance.label('total_credits_received'),
        func.coalesce(recognitions_count_sub.c.total_recognitions, 0).label('total_recognitions'),
        func.coalesce(endorsements_count_sub.c.total_endorsements, 0).label('total_endorsements')
    ).outerjoin(
        recognitions_count_sub, Student.id == recognitions_count_sub.c.recipient_id
    ).outerjoin(
        endorsements_count_sub, Student.id == endorsements_count_sub.c.recipient_id
    ).order_by(
        desc('total_credits_received'),
        asc('student_id')
    ).limit(limit)
    
    results = leaderboard_query.all()
    
    leaderboard = [
        {
            "rank": index + 1,
            "student_id": row.student_id,
            "student_name": row.student_name,
            "total_credits_generated": row.total_credits_received,
            "total_recognitions_received": row.total_recognitions,
            "total_endorsements_received": row.total_endorsements
        }
        for index, row in enumerate(results)
    ]

    return jsonify(leaderboard), 200


# --- Root Endpoint (for testing) ---
@app.route('/')
def index():
    return "Welcome to the Boostly API!"

# --- Run Application ---

if __name__ == '__main__':
    with app.app_context():
        # This creates the tables based on models in database.py
        db.create_all()
    
    # We run the app from this file
    app.run(debug=False, port=5000)