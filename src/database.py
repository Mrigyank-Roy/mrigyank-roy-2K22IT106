from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date, timedelta
from sqlalchemy import func, desc, asc, distinct


db = SQLAlchemy()

# --- Database Models ---

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    
    # redeemable_balance: Credits RECEIVED from others.
    redeemable_balance = db.Column(db.Integer, default=0)
    
    # sending_balance: Credits they can GIVE. This resets monthly.
    sending_balance = db.Column(db.Integer, default=100)
    
    # monthly_spent: Tracks the "monthly sending limit" of 100.
    monthly_spent = db.Column(db.Integer, default=0)
    
    last_reset = db.Column(db.Date, default=date.today)

    recognitions_sent = db.relationship('Recognition', 
                                        foreign_keys='Recognition.sender_id', 
                                        backref='sender', 
                                        lazy=True)
    
    recognitions_received = db.relationship('Recognition', 
                                            foreign_keys='Recognition.recipient_id', 
                                            backref='recipient', 
                                            lazy=True)
    
    endorsements_given = db.relationship('Endorsement', 
                                         backref='endorser', 
                                         lazy=True)

    def check_and_apply_reset(self):
        """
        Implements the "lazy reset" logic.
        Checks if a new month has started since the last reset.
        If so, applies the monthly credit reset and carry-forward rule.
        """
        today = date.today()
        if today.month != self.last_reset.month or today.year != self.last_reset.year:
            
            # --- Step-Up Challenge: Credit Reset Logic ---
            unused_credits = self.sending_balance
            carry_forward = min(unused_credits, 50)
            
            self.sending_balance = 100 + carry_forward
            self.monthly_spent = 0
            self.last_reset = today
            
            return True # Indicates a reset was performed
        return False # Indicates no reset was needed

    def to_dict(self):
        """Helper function to convert student object to a dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "redeemable_balance": self.redeemable_balance,
            "sending_balance": self.sending_balance,
            "monthly_spent": self.monthly_spent,
            "last_reset": self.last_reset.isoformat()
        }

class Recognition(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    amount = db.Column(db.Integer, nullable=False)
    message = db.Column(db.String(255), nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    endorsements = db.relationship('Endorsement', 
                                   backref='recognition', 
                                   lazy=True, 
                                   cascade="all, delete-orphan")
    
    @property
    def endorsement_count(self):
        """Provides a simple count of endorsements."""
        return len(self.endorsements)
    
    def to_dict(self):
        """Helper function to convert recognition object to a dictionary."""
        return {
            "id": self.id,
            "sender_id": self.sender_id,
            "sender_name": self.sender.name,
            "recipient_id": self.recipient_id,
            "recipient_name": self.recipient.name,
            "amount": self.amount,
            "message": self.message,
            "timestamp": self.timestamp.isoformat(),
            "endorsement_count": self.endorsement_count
        }


class Endorsement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    recognition_id = db.Column(db.Integer, db.ForeignKey('recognition.id'), nullable=False)
    endorser_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Ensures a user (endorser_id) can't endorse the same recognition (recognition_id) more than once.
    __table_args__ = (db.UniqueConstraint('recognition_id', 'endorser_id', name='_recognition_endorser_uc'),)