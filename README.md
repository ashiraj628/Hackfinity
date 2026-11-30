Tushar Singh(123102037) -Frontend  
Aditya Kumar(123105048)- Backend  
Ashish Kumar Yadav(123102039)- Authentication & Security and Artificial Intelligence  


What our project is?
 
BankEase is an AI-powered smart banking onboarding platform designed to simplify and improve the customer onboarding experience.
Traditional banking onboarding is often slow, confusing, and full of repetitive paperwork—causing many customers to give up before finishing.
BankEase makes the process effortless with an intelligent assistant, step-by-step KYC guidance, auto-saved progress, and real-time loan tracking. 
At the same time, its analytics dashboard helps banks pinpoint why applicants drop off so they can continuously improve the customer journey.

## 🎯 Problem Statement

Traditional banking onboarding processes often suffer from several challenges:

- Customers are unaware of the documents required before starting an application.
- Complex registration and login procedures create unnecessary friction.
- Customers may lose their application progress if they leave the website or log out midway.
- Lack of clear progress tracking makes it difficult to understand the current stage and next required action.
- Banks have limited visibility into customer drop-off points during onboarding.
- Incomplete application data and progress are not preserved for a defined period, forcing customers to restart instead of resuming from where they left off.

  ## 💡 Our Solution

BankEase aims to simplify and improve the banking onboarding experience through:

- **AI-Powered Assistance:** Helps customers understand the required documents before starting an application.
- **Guided KYC Verification:** Simplifies document submission and verification through a step-by-step process.
- **Smart Progress Tracking:** Allows customers to track their current application stage and understand the next required action.
- **Save & Resume:** Temporarily saves incomplete application data so customers can resume from where they left off.
- **Admin Analytics Dashboard:** Helps banks analyze customer activity and identify stages with the highest drop-off rates.
- **Improved Customer Experience:** Makes banking onboarding simpler, faster, and more transparent.

  

# BankEase

## Project Structure

```text
BankEase/
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── assets/
│   │   ├── components/
│   │   │   ├── common/
│   │   │   ├── onboarding/
│   │   │   ├── assistant/
│   │   │   └── dashboard/
│   │   ├── pages/
│   │   │   ├── Home.jsx
│   │   │   ├── Login.jsx
│   │   │   ├── Register.jsx
│   │   │   ├── UserDashboard.jsx
│   │   │   ├── KYCVerification.jsx
│   │   │   ├── LoanApplication.jsx
│   │   │   ├── ApplicationTracking.jsx
│   │   │   └── AdminDashboard.jsx
│   │   ├── services/
│   │   ├── context/
│   │   ├── hooks/
│   │   ├── routes/
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── .env.example
│   └── package.json
│
├── backend/
│   ├── app/
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── security.py
│   │   │   └── database.py
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── routers/
│   │   │   ├── auth.py
│   │   │   ├── onboarding.py
│   │   │   ├── kyc.py
│   │   │   ├── documents.py
│   │   │   ├── assistant.py
│   │   │   ├── loans.py
│   │   │   └── admin.py
│   │   ├── services/
│   │   ├── ai/
│   │   │   ├── gemini_client.py
│   │   │   ├── document_assistant.py
│   │   │   └── prompts.py
│   │   ├── utils/
│   │   ├── dependencies.py
│   │   └── main.py
│   ├── uploads/
│   ├── tests/
│   ├── .env.example
│   └── requirements.txt
│
├── database/
│   ├── schema.sql
│   └── seed_data.sql
│
├── docs/
│   ├── architecture.png
│   ├── database_design.png
│   └── API_DOCUMENTATION.md
│
├── .gitignore
├── README.md
└── LICENSE
```

## 🛠️ Tech Stack

### Tushar Singh(123102037) -Frontend
- **React.js (Vite)** – Building a fast, responsive user interface.
- **Tailwind CSS** – Modern and responsive UI styling.
- **React Router DOM** – Client-side routing and navigation.
- **Axios** – Communication with backend REST APIs.
- **Lucide React** – UI icons.
- **Recharts** – Data visualization and admin analytics.
- **React Hook Form** – Form state management.
- **Zod** – Form validation.

### Aditya Kumar(123105048)- Backend
- **Python** – Backend programming language.
- **FastAPI** – Building RESTful APIs and backend services.
- **Uvicorn** – ASGI server for running FastAPI.
- **Pydantic** – Request and response data validation.
- **SQLAlchemy** – Database ORM and query management.
- **Alembic** – Database schema migrations.

### Database & Storage
- **PostgreSQL** – Relational database for users, applications, documents metadata, KYC status, loans and analytics.
- **Private File Storage** – Secure storage for uploaded customer documents.

Ashish Kumar Yadav(123102039){
 ### Artificial Intelligence
 - **OpenAI API** – Powering the AI onboarding assistant.
 - **GPT Model** – Context-aware customer guidance and document explanations.
 - **Prompt Engineering** – Designing reliable AI instructions and responses.
 - **Context Engineering** – Providing application-stage information and missing-document context to the AI.
 - **Rule-Based Validation** – Handling document requirements, onboarding progress and verification rules.
 
 ### Authentication & Security
 - **JWT (JSON Web Tokens)** – User authentication.
 - **Argon2** – Secure password hashing.
 - **Role-Based Access Control (RBAC)** – Customer and admin authorization.
 - **Environment Variables** – Secure API key and configuration management.
 - **File Validation** – Document type and size validation.
}

### Development & Testing Tools
- **Visual Studio Code** – Development environment.
- **Git & GitHub** – Version control and collaboration.
- **Postman** – API testing.
- **Swagger UI** – API documentation and testing.

### Deployment (Planned / Optional)
- **Vercel** – Frontend hosting.
- **Render** – Backend hosting.
- **Supabase / Neon** – Managed PostgreSQL hosting.
- **Docker** – Application containerization.

