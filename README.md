# 💸 Expense Tracker API (RESTful)

A high-performance, secure backend for personal finance management. Built with a focus on **stateless authentication**, **modular architecture**, and **relational data integrity**.

---

## 🏗️ System Architecture

The API follows a decoupled architectural pattern, ensuring that business logic is separated from data access and routing.



### Core Engineering Decisions:
* **Security:** Passwords are never stored in plain text; we use **Bcrypt** for adaptive hashing.
* **Authentication:** Implements **JWT (JSON Web Tokens)** to allow for a stateless, scalable backend.
* **ORM Layer:** Utilizes **SQLAlchemy** to map Python classes to PostgreSQL tables, providing an abstraction layer that prevents SQL injection.
* **Environment Safety:** All secrets (DB credentials, JWT keys) are managed via `.env` to follow the **12-Factor App** methodology.

---

## 🛠️ Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Runtime** | Python 3.x |
| **Framework** | Flask |
| **Database** | PostgreSQL |
| **ORM** | SQLAlchemy |
| **Auth** | Flask-JWT-Extended |
| **Security** | Flask-Bcrypt |

---

## 📂 Project Structure

```text
expense_tracker_api/
├── app.py              # Application entry point & configuration
├── .env                # Sensitive environment variables (ignored by git)
├── .gitignore          # Prevents tracking of venv and secrets
└── requirements.txt    # Dependency manifest

