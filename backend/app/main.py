"""FastAPI main application entry point."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
import os

from app.database import connect_to_mongo, close_mongo_connection
from app.routes import auth, medications, ocr, interactions


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    await connect_to_mongo()
    
    # Pre-load the GNN model (optional, can be done lazily)
    try:
        from app.services.interaction_service import load_model
        load_model()
    except Exception as e:
        print(f"Warning: Could not pre-load GNN model: {e}")
    
    yield
    
    # Shutdown
    await close_mongo_connection()


# Create FastAPI app
app = FastAPI(
    title="Medicine Interaction Checker",
    description="Check drug interactions using AI-powered analysis",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router)
app.include_router(medications.router)
app.include_router(ocr.router)
app.include_router(interactions.router)

# Get frontend directory path
FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "frontend")


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "Medicine Interaction Checker"}


# Serve static files if frontend exists
if os.path.exists(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
    app.mount("/css", StaticFiles(directory=os.path.join(FRONTEND_DIR, "css")), name="css")
    app.mount("/js", StaticFiles(directory=os.path.join(FRONTEND_DIR, "js")), name="js")
    
    @app.get("/")
    async def serve_index():
        """Serve the login page."""
        return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))
    
    @app.get("/dashboard")
    async def serve_dashboard():
        """Serve the dashboard page."""
        return FileResponse(os.path.join(FRONTEND_DIR, "dashboard.html"))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
