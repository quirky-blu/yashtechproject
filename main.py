from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from core.mcq_generation.MCQ_gen import generate_question
from core.mcq_generation.memory_fetcher import get_next_question_context
from core.mcq_generation.mcq_verify import verify_mcq
from core.memory_updation.memory_updater import update_history, update_mastery
from core.profile.profile_handler import (
    authenticate_user,
    check_username,
    confirm_password,
    load_profile,
    make_profile,
    save_password,
)
from core.profile.password_verification import generate_password, send_password_email
from core.profile.progress_report import get_progress_report
from core.profile.update_goals import update_goals


app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CheckUsernameRequest(BaseModel):
    username: str


class LoginRequest(BaseModel):
    username: str
    password: str


class MakeProfileRequest(BaseModel):
    username: str
    email: str
    password: str
    goal_description: str


class NextQuestionRequest(BaseModel):
    username: str


class CheckAnswerRequest(BaseModel):
    username: str
    mcq: dict
    user_answer: str


class RequestpasswordRequest(BaseModel):
    username: str
    email: str


class ConfirmpasswordRequest(BaseModel):
    username: str
    email: str
    password: str
    new_password: str


class ProgressRequest(BaseModel):
    username: str
    password: str


class GoalUpdateRequest(BaseModel):
    username: str
    password: str
    goal_text: str


@app.post("/check_username")
async def check_user_exists(request: CheckUsernameRequest):
    exists = check_username(request.username)
    return JSONResponse({"exists": exists, "username": request.username})


@app.post("/login")
async def login(request: LoginRequest):
    if not authenticate_user(request.username, request.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    return JSONResponse({"success": True, "username": request.username})


@app.post("/make_profile")
async def create_profile(request: MakeProfileRequest):
    if check_username(request.username):
        raise HTTPException(status_code=400, detail="Username already exists")

    if not request.password:
        raise HTTPException(status_code=400, detail="Password is required")

    make_profile(request.username, request.email, request.password, request.goal_description)
    return JSONResponse({"success": True, "username": request.username, "message": "Profile created successfully"})


@app.post("/request-password")
async def request_password(request: RequestpasswordRequest):
    profile = load_profile(request.username)
    if not profile or profile.get("email") != request.email:
        raise HTTPException(status_code=404, detail="User not found")

    password = generate_password()
    save_password(request.username, password)
    success = send_password_email(request.email, password)
    
    if not success:
        raise HTTPException(status_code=500, detail="Failed to send password. Check SMTP configuration.")
    
    return JSONResponse({"success": True, "message": "password sent to your email"})


@app.post("/confirm-password")
async def confirm_password_route(request: ConfirmpasswordRequest):
    profile = load_profile(request.username)
    if not profile or profile.get("email") != request.email:
        raise HTTPException(status_code=404, detail="User not found")

    if not confirm_password(request.username, request.password, request.new_password):
        raise HTTPException(status_code=400, detail="Invalid password")

    return JSONResponse({"success": True, "message": "Password updated successfully"})


@app.post("/progress")
async def progress_report(request: ProgressRequest):
    if not authenticate_user(request.username, request.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    rows = get_progress_report(request.username)
    return JSONResponse({"mastery": [[topic, mastery, comment] for topic, mastery, comment in rows]})


@app.post("/new_goals")
async def new_goals(request: GoalUpdateRequest):
    if not authenticate_user(request.username, request.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    profile = update_goals(request.username, request.goal_text, mode="replace")
    return JSONResponse({"success": True, "message": "Goals updated successfully", "description": profile.get("description")})


@app.post("/add_goals")
async def add_goals(request: GoalUpdateRequest):
    if not authenticate_user(request.username, request.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    profile = update_goals(request.username, request.goal_text, mode="append")
    return JSONResponse({"success": True, "message": "Goals added successfully", "description": profile.get("description")})


@app.post("/next-question")
async def get_next_question(request: NextQuestionRequest):
    if not check_username(request.username):
        raise HTTPException(status_code=404, detail="User not found")

    context = get_next_question_context(request.username)
    mcq = generate_question(request.username, context)
    verified_mcq = verify_mcq(mcq)
    return JSONResponse(verified_mcq)


@app.post("/check_answer")
async def check_answer(request: CheckAnswerRequest):
    if not check_username(request.username):
        raise HTTPException(status_code=404, detail="User not found")

    status = update_history(request.username, request.mcq, request.user_answer)
    topic = request.mcq.get("topic", "unknown")
    update_mastery(request.username, topic, status, request.mcq)

    return JSONResponse({"status": status, "correct_answer": request.mcq["answer"], "message": "Answer recorded"})


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
