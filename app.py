import os
from dotenv import load_dotenv
from flask import Flask,request,jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager,create_access_token,jwt_required,get_jwt_identity,create_refresh_token,set_access_cookies,set_refresh_cookies,get_jwt
from flask_bcrypt import Bcrypt
from datetime import datetime, timedelta
from sqlalchemy import func
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

load_dotenv()
app =Flask(__name__)
CORS(app)

limiter = Limiter(
    get_remote_address,   # key function (IP-based)
    app=app,
    default_limits=["100 per minute"]
)

app.config['SQLALCHEMY_DATABASE_URI']=os.getenv("DATABASE_URI")
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JWT_SECRET_KEY'] = os.getenv("JWT_SECRET_KEY")
app.config['JWT_ACCESS_TOKEN_EXPIRES']=timedelta(minutes=20)
app.config['JWT_REFRESH_TOKEN_EXPIRES'] = timedelta(days=7)
app.config['JWT_TOKEN_LOCATION'] = ['cookies']
app.config['JWT_COOKIE_SECURE'] = os.getenv("FLASK_ENV") == "production"
app.config['JWT_COOKIE_CSRF_PROTECT'] = False
app.config['JWT_BLACKLIST_ENABLED'] = True
app.config['JWT_BLACKLIST_TOKEN_CHECKS'] = ['refresh']



db=SQLAlchemy(app)
bcrypt=Bcrypt(app)
jwt=JWTManager(app)

revoked_tokens = set()

@jwt.token_in_blocklist_loader
def check_if_token_revoked(jwt_header, jwt_payload):
    return jwt_payload["jti"] in revoked_tokens


class User(db.Model):
    __tablename__="user_table"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    transaction=db.relationship('Transaction',backref='user',lazy=True)

class Transaction(db.Model):
    __tablename__="transaction_table"

    id=db.Column(db.Integer,primary_key=True)
    amount=db.Column(db.Float,nullable=False)
    type = db.Column(db.String(20), nullable=False, default="expense")
    description=db.Column(db.String(200),nullable=False)
    category=db.Column(db.String(50),default="General")
    date=db.Column(db.DateTime,default=db.func.now())
    user_id=db.Column(db.Integer,db.ForeignKey('user_table.id'),nullable=False)

with app.app_context():
    db.create_all()

# Route to Add Expense
@app.route('/transactions',methods=['POST'])
@jwt_required()
def add_transactions():
    current_user_id=get_jwt_identity()
    data=request.get_json()
    if not data:
        return jsonify({"message": "Invalid request"}), 400

    if data['amount'] <= 0:
        return jsonify({"message": "Amount must be positive"}), 400

    new_tx=Transaction(
        amount=data['amount'],
        description=data['description'],
        category=data.get('category','General'),
        type=data.get('type','expense'),
        user_id=current_user_id
    )

    if 'date' in data and data['date']:
        try:
            new_tx.date=datetime.strptime(data['date'],'%Y-%m-%d')
        except ValueError:
            return jsonify({"message":"Invalid Date format. Use YYYY-MM-DD"}),400
        

    db.session.add(new_tx)
    db.session.commit()
    return jsonify({"message":"Transaction Added","Transaction":{
        "id": new_tx.id,
        "amount":new_tx.amount,
        "category":new_tx.category,
        "description":new_tx.description,
        "date":new_tx.date.strftime('%Y-%m-%d')
    }}), 201

# Route to Delete the Expense 
@app.route('/transactions/<int:id>',methods=['DELETE'])
@jwt_required()
def delete_transaction(id):
    current_user_id=get_jwt_identity()
    tx=Transaction.query.filter_by(id=id,user_id=current_user_id).first()

    if not tx:
        return jsonify({"message":"Transaction Not Found"}),404
    
    db.session.delete(tx)
    db.session.commit()
    return jsonify({"message":"Transaction Removed"}),200


# Route to Filter the data by category or date range
@app.route('/gettransactions',methods=['GET'])
@jwt_required()
def get_transactions():
    current_user_id=get_jwt_identity()

    category=request.args.get('category')
    start_date=request.args.get('start_date')
    end_date=request.args.get('end_date')
    type_filter=request.args.get('type')

    query=Transaction.query.filter_by(user_id=current_user_id)

    if category:
        query=query.filter(Transaction.category==category)
    if type_filter:
        if type_filter.lower() in ['income','expense']:
            query=query.filter(Transaction.type==type_filter.lower())
    try:
        if start_date:
            start_dt=datetime.strptime(start_date,'%Y-%m-%d')
            query=query.filter(Transaction.date>=start_dt)
        if end_date:
            end_dt=datetime.strptime(end_date,'%Y-%m-%d') + timedelta(days=1)
            query=query.filter(Transaction.date<end_dt)
    except ValueError:
        return jsonify({"message":"Invalid date format. Use YYYY-MM-DD"}),400
    
    transactions=query.order_by(Transaction.date.desc()).all()
    results=[]
    for tx in transactions:
        results.append({
            "id": tx.id,
            "amount": tx.amount,
            "description": tx.description,
            "category": tx.category,
            "date": tx.date.strftime('%Y-%m-%d')
        })
    return jsonify(results), 200

# Route to perform analysis and also works when filter is applied
@app.route('/summary',methods=['GET'])
@jwt_required()
def get_summary():
    current_user_id=get_jwt_identity()

    category=request.args.get('category')
    start_date=request.args.get('start_date')
    end_date=request.args.get("end_date")

    query=[Transaction.user_id==current_user_id]

    if category:
        query.append(Transaction.category==category)
    try:
        if start_date:
            start_dt=datetime.strptime(start_date,"%Y-%m-%d")
            query.append(Transaction.date>=start_dt)
        
        if end_date:
            end_dt=datetime.strptime(end_date,"%Y-%m-%d")
            query.append(Transaction.date<end_dt + timedelta(days=1))
    except ValueError:
        return jsonify({"message": "Invalid date format. Use YYYY-MM-DD"}),400
    
    income=db.session.query(
        func.sum(Transaction.amount)
    ).filter(
        Transaction.type=='income',
        *query
    ).scalar() or 0.0

    expenses=db.session.query(
        func.sum(Transaction.amount)
    ).filter(
        Transaction.type=='expense',
        *query
    ).scalar() or 0.0

    balance=income-expenses

    return jsonify({
        "total_income": round(income, 2),
        "total_expenses": round(expenses, 2),
        "net_balance": round(balance, 2)
    }),200

# Route to Check the Server
@app.route('/')
def home():
    return {"message":"This is first Page"}

# Route to Register New User
@app.route("/register",methods=['POST'])
def register():
    data=request.get_json()
    if not data:
        return jsonify({"message": "Invalid request"}), 400


    if User.query.filter_by(username=data['username']).first():
        return jsonify({"message":"User already Exist"}),400
    
    hashed_password=bcrypt.generate_password_hash(data["password"]).decode("utf-8")

    new_user= User(username=data['username'],password=hashed_password)
    db.session.add(new_user)
    db.session.commit()
    return jsonify({"message":"User registered Successfully"}),201


# Route to Login User
@limiter.limit('5 per minute')
@app.route('/login', methods=['POST'])
def login():
    data=request.get_json()
    if not data:
        return jsonify({"message": "Invalid request"}), 400

    user= User.query.filter_by(username=data['username']).first()

    if user and bcrypt.check_password_hash(user.password,data['password']):
        access_token= create_access_token(identity=str(user.id))
        refresh_token=create_refresh_token(identity=str(user.id))
        response= jsonify({"message":"Login Successful"})
        set_access_cookies(response,access_token)
        set_refresh_cookies(response,refresh_token)
        return response,200
    
    return jsonify({"message":"Invalid Username or Password"}),401


@app.errorhandler(500)
def server_error(e):
    return jsonify({"message": "Internal Server Error"}), 500


# Route to Create refresh token
@app.route('/refresh',methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    user_id=get_jwt_identity()
    new_access=create_access_token(identity=user_id)
    response= jsonify({"message":"token refreshed"})
    set_access_cookies(response,new_access)
    return response,200


@app.route('/logout',methods=['POST'])
@jwt_required(refresh=True)
def logout():
    jti=get_jwt()["jti"]
    revoked_tokens.add(jti)
    response=jsonify({'message':"logged out"})
    response.delete_cookie("access_token_cookie")
    response.delete_cookie("refresh_token_cookie")
    return response,200

if __name__ == '__main__':
    app.run(debug=True, port=5000)