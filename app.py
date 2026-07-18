from fileinput import filename
from flask import Flask, render_template,request,redirect,flash,session
from config import db, cursor,EMAIL_ADDRESS, EMAIL_APP_PASSWORD
from flask import jsonify
import random
import smtplib
import bcrypt
from email.mime.text import MIMEText
import os
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

app = Flask(__name__)
app.secret_key = "one_lost_hope_secret_key"
app.config["UPLOAD_FOLDER"] = "static/uploads/lost"
app.config["FOUND_UPLOAD_FOLDER"] = "static/uploads/found"
app.config["PROFILE_UPLOAD_FOLDER"] = "static/uploads/profile"
app.config["CHAT_UPLOAD_FOLDER"] = "static/uploads/chat"

os.makedirs(app.config["CHAT_UPLOAD_FOLDER"], exist_ok=True)

os.makedirs(app.config["PROFILE_UPLOAD_FOLDER"], exist_ok=True)
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
os.makedirs(app.config["FOUND_UPLOAD_FOLDER"], exist_ok=True)

@app.route("/")
def home():
    return render_template("login.html")

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "GET":
        return render_template("login.html")

    email = request.form["email"]
    
    

    password = request.form["password"]

    sql = "SELECT * FROM users WHERE email=%s"
    cursor.execute(sql, (email,))
    user = cursor.fetchone()
    
   

    if user:

      stored_password = user[6]

      if bcrypt.checkpw(password.encode("utf-8"), stored_password.encode("utf-8")):

        session["user_id"] = user[0]
        session["user_name"] = user[1]

        cursor.execute("""
        UPDATE users
        SET is_online=1
        WHERE id=%s
        """,(user[0],))
        db.commit()

        return redirect("/dashboard")

    flash("Invalid Email or Password")
    return redirect("/login")

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "GET":
        return render_template("register.html")

    full_name = request.form["full_name"]
    age = request.form["age"]
    gender = request.form["gender"]
    email = request.form["email"]
    phone = request.form["phone"]
    
    cursor.execute(
    "SELECT id FROM users WHERE phone=%s",
    (phone,)
)

    existing_phone = cursor.fetchone()

    if existing_phone:
      flash("Phone number already exists. Please try another number.")
      return render_template("register.html")

    password = request.form["password"]
    confirm_password = request.form["confirm_password"]

    if password != confirm_password:
       flash("Passwords do not match")
       return render_template("register.html")

    hashed_password = bcrypt.hashpw(
      password.encode("utf-8"),
      bcrypt.gensalt()
    ).decode("utf-8")

    sql = """
    INSERT INTO users
    (full_name, age, gender, email, phone, password)
    VALUES (%s,%s,%s,%s,%s,%s)
    """

    values = (
        full_name,
        age,
        gender,
        email,
        phone,
        hashed_password
    )

    cursor.execute(sql, values)
    db.commit()

    session.pop("register_email", None)
    session.pop("register_otp", None)
    session.pop("email_verified", None)

    flash("Registration Successful")

    return redirect("/")

@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():

    if request.method == "GET":
        return render_template("forgot_password.html")

    email = request.form["email"]
    action = request.form.get("action")

    cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
    user = cursor.fetchone()

    if not user:
        flash("Email not registered")
        return redirect("/forgot-password")

    # ---------------- SEND OTP ----------------
    if action == "send_otp":

        otp = random.randint(100000, 999999)

        cursor.execute("""
            INSERT INTO password_reset_otp
            (user_id, otp, expiry_time, verified)
            VALUES (%s, %s, DATE_ADD(NOW(), INTERVAL 5 MINUTE), FALSE)
        """, (user[0], str(otp)))

        db.commit()

        send_otp_email(email,  otp ,"forgot")

        flash("OTP Sent Successfully")

        return render_template(
            "forgot_password.html",
            email=email,
            show_otp=True
        )
        
       

    # ---------------- VERIFY OTP ----------------
    elif action == "verify_otp":

        otp = request.form["otp"]

        cursor.execute("""
            SELECT id
            FROM password_reset_otp
            WHERE user_id=%s
            AND otp=%s
            AND verified=0
            AND expiry_time > NOW()
            ORDER BY id DESC
            LIMIT 1
        """, (user[0], otp))

        otp_data = cursor.fetchone()

        if otp_data:

            cursor.execute("""
                UPDATE password_reset_otp
                SET verified=1
                WHERE id=%s
            """, (otp_data[0],))

            db.commit()

            flash("OTP Verified Successfully")

            return render_template(
                "forgot_password.html",
                email=email,
                show_reset=True
            )

        else:

            flash("Invalid or Expired OTP")

            return render_template(
                "forgot_password.html",
                email=email,
                show_otp=True
            )

    # ---------------- RESET PASSWORD ----------------
    elif action == "reset_password":

        new_password = request.form["new_password"]
        confirm_password = request.form["confirm_password"]

        if new_password != confirm_password:

            flash("Passwords do not match")

            return render_template(
                "forgot_password.html",
                email=email,
                show_reset=True
            )

        hashed_password = bcrypt.hashpw(
            new_password.encode("utf-8"),
            bcrypt.gensalt()
        ).decode("utf-8")

        cursor.execute("""
            UPDATE users
            SET password=%s
            WHERE id=%s
        """, (hashed_password, user[0]))

        db.commit()

        flash("Password Updated Successfully")

        return redirect("/")

    return redirect("/forgot-password")
    


@app.route("/send-register-otp", methods=["POST"])
def send_register_otp():

    data = request.get_json()

    email = data["email"]

    cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
    user = cursor.fetchone()

    if user:
        return jsonify({
            "status": "error",
            "message": "Email already registered."
        })

    otp = random.randint(100000, 999999)

    session["register_email"] = email
    session["register_otp"] = str(otp)

    send_otp_email(email, otp,"register")

    return jsonify({
        "status": "success",
        "message": "OTP sent successfully."
    })
    
    
    
@app.route("/verify-register-otp", methods=["POST"])
def verify_register_otp():

    data = request.get_json()

    email = data["email"]
    otp = data["otp"]

    if (
        session.get("register_email") == email and
        session.get("register_otp") == otp
    ):

        session["email_verified"] = True

        return jsonify({
            "status": "success",
            "message": "Email Verified Successfully."
        })

    return jsonify({
        "status": "error",
        "message": "Invalid OTP."
    })
    
    

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect("/")

    # Lost Items Count
    cursor.execute("""
        SELECT COUNT(*)
        FROM lost_items
        WHERE user_id=%s
    """, (session["user_id"],))
    lost_count = cursor.fetchone()[0]

    # Found Items Count
    cursor.execute("""
        SELECT COUNT(*)
        FROM found_items
        WHERE user_id=%s
    """, (session["user_id"],))
    found_count = cursor.fetchone()[0]

    # Matched Items Count
    cursor.execute("""
        SELECT COUNT(*)
        FROM item_matches
        JOIN lost_items
        ON item_matches.lost_item_id = lost_items.id
        WHERE lost_items.user_id=%s
    """, (session["user_id"],))
    matched_count = cursor.fetchone()[0]
    
    
    cursor.execute("""

     SELECT COUNT(*)

     FROM chats

     WHERE receiver_id=%s

     AND is_read=0

     """,(session["user_id"],))

    unread_count=cursor.fetchone()[0]
    
    # ---------------- Recent Feed ----------------

    cursor.execute("""

       SELECT
       id,
       item_name,
       item_colour,
       location,
       lost_date,
       item_image,
       'Lost' AS item_type

       FROM lost_items

       UNION ALL

       SELECT
          id,
          item_name,
          item_colour,
          location,
          found_date,
          item_image,
          'Found' AS item_type

        FROM found_items

        ORDER BY 5 DESC

        """)

    recent_feed = cursor.fetchall()

    cursor.execute("""
     SELECT profile_photo
      FROM users
      WHERE id=%s
      """, (session["user_id"],))

    profile = cursor.fetchone()
    
    print("PROFILE =",profile)
    
    return render_template(
    "dashboard.html",
    lost_count=lost_count,
    found_count=found_count,
    matched_count=matched_count,
    recent_feed=recent_feed,
    unread_count=unread_count,
    profile=profile
)

@app.route("/logout")
def logout():
    cursor.execute("""
    UPDATE users
    SET
    is_online=0,
    last_seen=NOW()
    WHERE id=%s
    """,(session["user_id"],))
    db.commit()

    session.clear()
    return redirect("/")

def send_otp_email(receiver_email, otp, purpose):

    try:

        if purpose == "register":

            subject = "One Lost Hope - Email Verification OTP"

            body = f"""
Hello 👋,

Welcome to One Lost Hope!

Thank you for creating an account with us.

To complete your registration, please verify your email address.

Your Email Verification OTP:

🔐 {otp}

This OTP is valid for 5 minutes.

If you did not create this account, you can safely ignore this email.

Regards,
✨ One Lost Hope Team
"""


        elif purpose == "forgot":

            subject = "One Lost Hope - Password Reset OTP"

            body = f"""
Hello 👋,

You requested a password reset for your One Lost Hope account.

Your Password Reset OTP:

🔐 {otp}

This OTP is valid for 5 minutes.

If you did not request this password reset, please ignore this email. Your account remains secure.

Regards,
✨ One Lost Hope Team
"""


        message = MIMEText(body)

        message["Subject"] = subject
        message["From"] = EMAIL_ADDRESS
        message["To"] = receiver_email


        server = smtplib.SMTP("smtp.gmail.com",587)

        server.starttls()

        server.login(
            EMAIL_ADDRESS,
            EMAIL_APP_PASSWORD
        )

        server.send_message(message)

        server.quit()


        print("OTP Email Sent Successfully")


    except Exception as e:

        print("Email Error:",e)
        
def create_notification(user_id, title, message):

         cursor.execute("""
        INSERT INTO notifications
        (
            user_id,
            title,
            message
        )
        VALUES
        (%s, %s, %s)
    """,
    (
        user_id,
        title,
        message
    ))

         db.commit()
    
    
def send_match_email(receiver_email, item_name):

    try:

        subject = "One Lost Hope - Possible Match Found"

        body = f"""
Hello 👋,

Good News!

A possible match has been found for your item.

Item Name:
{item_name}

Please login to One Lost Hope and verify the match.

Thank you for using our platform.

Regards,
✨ One Lost Hope Team
"""


        message = MIMEText(body)

        message["Subject"] = subject
        message["From"] = EMAIL_ADDRESS
        message["To"] = receiver_email


        server = smtplib.SMTP("smtp.gmail.com", 587)

        server.starttls()

        server.login(
            EMAIL_ADDRESS,
            EMAIL_APP_PASSWORD
        )

        server.send_message(message)

        server.quit()


        print("Match Email Sent Successfully")


    except Exception as e:

        print("Match Email Error:", e)
        
        # ---------------- upload-lost ----------------
        
@app.route("/upload-lost", methods=["GET", "POST"])
def upload_lost():

    if "user_id" not in session:
        return redirect("/")

    if request.method == "GET":
        return render_template("upload_lost.html")

    photo = request.files["photo"]

    item_name = request.form["item_name"]
    item_colour = request.form["item_colour"]
    location = request.form["location"]
    lost_date = request.form["lost_date"]
    description = request.form["description"]

    filename = secure_filename(photo.filename)

    photo.save(
        os.path.join(
            app.config["UPLOAD_FOLDER"],
            filename
        )
    )

    sql = """
    INSERT INTO lost_items
    (
        user_id,
        item_name,
        item_colour,
        category,
        description,
        location,
        lost_date,
        item_image,
        status
    )
    VALUES
    (%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """

    values = (
        session["user_id"],
        item_name,
        item_colour,
        "",
        description,
        location,
        lost_date,
        filename,
        "Lost"
    )

    cursor.execute(sql, values)
    db.commit()
    
    cursor.execute(
           """
             SELECT email
            FROM users
          WHERE id=%s
             """,
    (session["user_id"],)
    )

    user_email = cursor.fetchone()[0]


    send_lost_email(
    user_email,
    item_name
            )

    flash("Lost Item Uploaded Successfully")

    return redirect("/dashboard")

def send_lost_email(receiver_email,item_name):

    subject="One Lost Hope - Lost Item Report Submitted"

    body=f"""
Hello 👋,

Your lost item report has been submitted successfully.

Item Name:
{item_name}

Our team will notify you if a possible match is found.

Thank you for using One Lost Hope.

Regards,
✨ One Lost Hope Team
"""

    message=MIMEText(body)

    message["Subject"]=subject
    message["From"]=EMAIL_ADDRESS
    message["To"]=receiver_email


    server=smtplib.SMTP("smtp.gmail.com",587)

    server.starttls()

    server.login(
    EMAIL_ADDRESS,
    EMAIL_APP_PASSWORD
    )

    server.send_message(message)

    server.quit()



# ---------------- lost-items ----------------


@app.route("/lost-items")
def lost_items():

    if "user_id" not in session:
        return redirect("/")

    cursor.execute("""
        SELECT *
        FROM lost_items
        WHERE user_id=%s
        ORDER BY id DESC
    """, (session["user_id"],))

    items = cursor.fetchall()

    return render_template(
        "lost_items.html",
        items=items
    )

 # ---------------- view-lost ----------------

@app.route("/view-lost/<int:item_id>")
def view_lost(item_id):

    if "user_id" not in session:
        return redirect("/")

    cursor.execute("""
        SELECT *
        FROM lost_items
        WHERE id=%s
    """, (item_id,))

    item = cursor.fetchone()

    if not item:
        flash("Item Not Found")
        return redirect("/dashboard")

    return render_template("view_lost.html", item=item)

 # ---------------- found-items ----------------

@app.route("/found-items")
def found_items():

    if "user_id" not in session:
        return redirect("/")

    cursor.execute("""
        SELECT *
        FROM found_items
        WHERE user_id=%s
        ORDER BY id DESC
    """, (session["user_id"],))

    items = cursor.fetchall()

    return render_template(
        "found_items.html",
        items=items
    )

# ---------------- upload-found ----------------

@app.route("/upload-found", methods=["GET", "POST"])
def upload_found():

    if "user_id" not in session:
        return redirect("/")

    if request.method == "GET":
        return render_template("upload_found.html")

    photo = request.files["photo"]

    item_name = request.form["item_name"]
    item_colour = request.form["item_colour"]
    location = request.form["location"]
    found_date = request.form["found_date"]
    description = request.form["description"]

    filename = secure_filename(photo.filename)

    found_path = os.path.join(
     app.root_path,
     app.config["FOUND_UPLOAD_FOLDER"],
     filename
    )

    print("Image Saving Path:", found_path)

    photo.save(found_path)

    sql = """
    INSERT INTO found_items
    (
        user_id,
        item_name,
        item_colour,
        category,
        description,
        location,
        found_date,
        item_image,
        status
    )
    VALUES
    (%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """

    values = (
        session["user_id"],
        item_name,
        item_colour,
        "",
        description,
        location,
        found_date,
        filename,
        "Found"
    )

    cursor.execute(sql, values)

    db.commit()


# -------- Send Found Item Email --------

    cursor.execute(
     """
    SELECT email
    FROM users
    WHERE id=%s
    """,
    (session["user_id"],)
     )

    user_email = cursor.fetchone()[0]


    send_found_email(
    user_email,
    item_name
    )


    check_matching(cursor.lastrowid)


    flash("Found Item Uploaded Successfully")

    return redirect("/found-items")

# ---------------- view-found ----------------

@app.route("/view-found/<int:item_id>")
def view_found(item_id):

    if "user_id" not in session:
        return redirect("/")

    cursor.execute("""
        SELECT *
        FROM found_items
        WHERE id=%s
        AND user_id=%s
    """, (item_id, session["user_id"]))

    item = cursor.fetchone()

    if not item:
        flash("Item Not Found")
        return redirect("/found-items")

    return render_template(
        "view_found.html",
        item=item
    )
    
    
    # ---------------- Automatic Matching ----------------

def check_matching(found_id):

    cursor.execute("""
        SELECT *
        FROM found_items
        WHERE id=%s
    """, (found_id,))

    found = cursor.fetchone()

    if not found:
        return


    cursor.execute("""
        SELECT *
        FROM lost_items
        WHERE status='Lost'
    """)

    lost_items = cursor.fetchall()


    for lost in lost_items:

        score = 0


        # Item Name
        if lost[2].lower() == found[2].lower():
            score += 40


        # Colour
        if lost[3].lower() == found[10].lower():
            score += 30


        # Location
        if lost[6].lower() == found[5].lower():
            score += 20


        # Date check
        if str(lost[7]) == str(found[6]):
            score += 10


        if score >= 70:

            cursor.execute("""
                INSERT INTO item_matches
                (
                    lost_item_id,
                    found_item_id,
                    match_score,
                    status
                )
                VALUES
                (%s,%s,%s,%s)
            """,
            (
                lost[0],
                found[0],
                score,
                "Matched"
            ))


            cursor.execute("""
                UPDATE lost_items
                SET status='Matched'
                WHERE id=%s
            """,
            (lost[0],))


            cursor.execute("""
                UPDATE found_items
                SET status='Matched'
                WHERE id=%s
            """,
            (found[0],))


            # ---------------- Dashboard Notifications ----------------

            create_notification(
              lost[1],
             "Item Matched",
             f"Your lost item '{lost[2]}' has a possible match."
            )

            create_notification(
            found[1],
            "Item Matched",
            f"Your found item '{found[2]}' matched a lost item."
            )

# ---------------- Email Notifications ----------------

            cursor.execute(
            "SELECT email FROM users WHERE id=%s",
            (lost[1],)
            )
            lost_email = cursor.fetchone()[0]

            send_match_email(
            lost_email,
            lost[2]
            )

            cursor.execute(
            "SELECT email FROM users WHERE id=%s",
            (found[1],)
            )
            found_email = cursor.fetchone()[0]

            send_match_email(
            found_email,
            found[2]
            )

            db.commit()
    
# ---------------- match-lost ----------------

@app.route("/match-lost")
def match_lost():

    if "user_id" not in session:
        return redirect("/")

    cursor.execute("""
        SELECT 
            item_matches.id,
            lost_items.item_name,
            lost_items.item_colour,
            lost_items.location,
            lost_items.lost_date,
            lost_items.item_image,
            item_matches.match_score,
            item_matches.status,
            found_items.item_name,
            found_items.item_image
        FROM item_matches

        JOIN lost_items
        ON item_matches.lost_item_id = lost_items.id

        JOIN found_items
        ON item_matches.found_item_id = found_items.id

        WHERE lost_items.user_id=%s

        ORDER BY item_matches.id DESC

    """,(session["user_id"],))


    matches = cursor.fetchall()


    return render_template(
        "match_lost.html",
        matches=matches
    )


# ---------------- match-found ----------------

@app.route("/match-found")
def match_found():

    if "user_id" not in session:
        return redirect("/")

    cursor.execute("""
        SELECT 
            item_matches.id,
            found_items.item_name,
            found_items.item_colour,
            found_items.location,
            found_items.found_date,
            found_items.item_image,
            item_matches.match_score,
            item_matches.status,
            lost_items.item_name,
            lost_items.item_image

        FROM item_matches

        JOIN found_items
        ON item_matches.found_item_id = found_items.id

        JOIN lost_items
        ON item_matches.lost_item_id = lost_items.id

        WHERE found_items.user_id=%s

        ORDER BY item_matches.id DESC

    """,(session["user_id"],))


    matches = cursor.fetchall()


    return render_template(
        "match_found.html",
        matches=matches
    )

# ---------------- Notifications ----------------

@app.route("/notifications")
def notifications():

    if "user_id" not in session:
        return redirect("/")

    cursor.execute("""
        SELECT *
        FROM notifications
        WHERE user_id=%s
        ORDER BY id DESC
    """,(session["user_id"],))

    notifications = cursor.fetchall()

    return render_template(
        "notifications.html",
        notifications=notifications
    )
    
    # ---------------- chat ----------------
    
    
@app.route("/chat/<int:item_id>")
def chat(item_id):

    if "user_id" not in session:
        return redirect("/login")

    # Item details
    cursor.execute("""
        SELECT id,user_id,item_name
        FROM lost_items
        WHERE id=%s
    """, (item_id,))

    item = cursor.fetchone()

    if not item:
        flash("Item Not Found")
        return redirect("/messages")

    owner_id = item[1]
    item_name = item[2]

    # Decide opposite user
    if owner_id == session["user_id"]:

        cursor.execute("""
            SELECT sender_id
            FROM chats
            WHERE item_id=%s
            AND sender_id!=%s
            ORDER BY sent_at DESC
            LIMIT 1
        """, (item_id, session["user_id"]))

        data = cursor.fetchone()

        if data:
            receiver_id = data[0]
        else:
            receiver_id = owner_id

    else:
        receiver_id = owner_id

    # Receiver Details
    cursor.execute("""
        SELECT
            full_name,
            is_online,
            last_seen
        FROM users
        WHERE id=%s
    """, (receiver_id,))

    receiver = cursor.fetchone()

    # All Messages
    cursor.execute("""
      SELECT
       sender_id,
      receiver_id,
      message,
       sent_at,
      is_read,
      image,
      latitude,
      longitude
     FROM chats
     WHERE item_id=%s
     ORDER BY sent_at ASC
     """, (item_id,))

    messages = cursor.fetchall()

    # Mark Read
    cursor.execute("""
        UPDATE chats
        SET is_read=1
        WHERE receiver_id=%s
        AND item_id=%s
        AND is_read=0
    """, (session["user_id"], item_id))

    db.commit()

    return render_template(
        "chat.html",
        receiver=receiver,
        receiver_id=receiver_id,
        item_id=item_id,
        item_name=item_name,
        messages=messages
    )
    
    
    # ---------------- send-message ----------------
    
    
@app.route("/send-message", methods=["POST"])
def send_message():

    sender = session["user_id"]
    receiver = request.form["receiver_id"]
    item_id = request.form["item_id"]
    message = request.form["message"]
    image = request.files.get("image")
    latitude = request.form.get("latitude")
    longitude = request.form.get("longitude")

    image_name = None

    if image and image.filename != "":

     image_name = secure_filename(image.filename)

     image.save(
        os.path.join(
     app.config["CHAT_UPLOAD_FOLDER"],
            image_name
        )
     )

    cursor.execute("""
      INSERT INTO chats
         (
            sender_id,
        receiver_id,
       item_id,
       message,
               image,
       latitude,
        longitude
         )
         VALUES
           (%s,%s,%s,%s,%s,%s,%s)
         """,
         (
       sender,
         receiver,
         item_id,
         message,
         image_name,
        latitude,
         longitude
         ))

    db.commit()

    return redirect(f"/chat/{item_id}")


# ---------------- Messages ----------------

@app.route("/messages")
def messages():

    if "user_id" not in session:
        return redirect("/")

    cursor.execute("""
        SELECT
            c.item_id,

            (
                SELECT message
                FROM chats c2
                WHERE c2.item_id=c.item_id
                ORDER BY c2.sent_at DESC
                LIMIT 1
            ) AS last_message,

            MAX(c.sent_at) AS last_message_time,

            SUM(
                CASE
                WHEN c.receiver_id=%s
                AND c.is_read=0
                THEN 1
                ELSE 0
                END
            ) AS unread_count,

            l.item_name,

            u.full_name,

            u.id,
            
            u.profile_photo

        FROM chats c

        JOIN lost_items l
        ON c.item_id=l.id

        JOIN users u
        ON l.user_id=u.id

        WHERE c.sender_id=%s
        OR c.receiver_id=%s

        GROUP BY c.item_id,l.item_name,u.full_name,u.id,u.profile_photo

        ORDER BY last_message_time DESC
    """,
    (
        session["user_id"],
        session["user_id"],
        session["user_id"]
    ))

    chats = cursor.fetchall()

    return render_template(
        "messages.html",
        chats=chats
    )
    
    # ---------------- unread-count ----------------
    
@app.route("/unread-count")
def unread_count():

    if "user_id" not in session:
        return jsonify({"count": 0})

    cursor.execute("""
        SELECT COUNT(*)
        FROM chats
        WHERE receiver_id=%s
        AND is_read=0
    """, (session["user_id"],))

    count = cursor.fetchone()[0]

    return jsonify({"count": count})


    # ---------------- profile ----------------
    
@app.route("/profile")
def profile():

    if "user_id" not in session:
        return redirect("/")

    cursor.execute("""
        SELECT
            full_name,
            age,
            gender,
            email,
            phone,
            profile_photo
        FROM users
        WHERE id=%s
    """, (session["user_id"],))

    user = cursor.fetchone()

    cursor.execute("""
        SELECT COUNT(*)
        FROM lost_items
        WHERE user_id=%s
    """, (session["user_id"],))

    lost_count = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM found_items
        WHERE user_id=%s
    """, (session["user_id"],))

    found_count = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM item_matches
        JOIN lost_items
        ON item_matches.lost_item_id = lost_items.id
        WHERE lost_items.user_id=%s
    """, (session["user_id"],))

    matched_count = cursor.fetchone()[0]

    return render_template(
        "profile.html",
        user=user,
        lost_count=lost_count,
        found_count=found_count,
        matched_count=matched_count
    )
    
    # ---------------- Edit Profile ----------------
    
@app.route("/edit-profile", methods=["GET", "POST"])
def edit_profile():

    if "user_id" not in session:
        return redirect("/")

    if request.method == "GET":

       cursor.execute("""
        SELECT
        full_name,
        age,
        gender,
        email,
        phone,
        profile_photo
         FROM users
         WHERE id=%s
        """, (session["user_id"],))

       user = cursor.fetchone()

       return render_template(
            "edit_profile.html",
            user=user
        )

    full_name = request.form["full_name"]
    age = request.form["age"]
    gender = request.form["gender"]
    phone = request.form["phone"]
    

    
    profile_photo = request.files.get("profile_photo")

    photo_name = None

    if profile_photo and profile_photo.filename != "":

     photo_name = secure_filename(profile_photo.filename)

    profile_photo.save(
        os.path.join(
            app.config["PROFILE_UPLOAD_FOLDER"],
            photo_name
        )
    )

    if photo_name:

      cursor.execute("""
        UPDATE users
        SET
            full_name=%s,
            age=%s,
            gender=%s,
            phone=%s,
            profile_photo=%s
        WHERE id=%s
        """,
        (
        full_name,
        age,
        gender,
        phone,
        photo_name,
        session["user_id"]
        ))

    else:

      cursor.execute("""
        UPDATE users
        SET
            full_name=%s,
            age=%s,
            gender=%s,
            phone=%s
        WHERE id=%s
        """,
       (
        full_name,
        age,
        gender,
        phone,
        session["user_id"]
    ))

    db.commit()

    session["user_name"] = full_name

    flash("Profile Updated Successfully")

    return redirect("/profile")

if __name__ == "__main__":
    load_dotenv()
    app.run(debug=True)
    
    
    
    
    
