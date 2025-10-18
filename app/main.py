# main.py
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

# Import routers
from app.routers import billing, data_discovery, unified_billing, wizard

from app.db import engine, Base
from app.models.billing_model import BillingProfile  # Import to register with Base


# Create FastAPI app
app = FastAPI(
    title="Unified Billing Service",
    description="Dynamic billing system with data discovery and AI-powered configuration",
    version="2.0.0"
)

@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    Base.metadata.create_all(bind=engine)
    print("✅ Database ready")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(billing.router)  # Billing profile management & bill generation
app.include_router(data_discovery.router)  # Data discovery
app.include_router(wizard.router)  # Wizard steps

# Static files (if needed)
# app.mount("/static", StaticFiles(directory="app/static"), name="static")

# Root endpoint
@app.get("/")
async def root():
    return {
        "message": "Unified Billing Service API",
        "version": "2.0.0",
        "endpoints": {
            "data_discovery": "/data-discovery",
            "wizard": "/wizard",
            "profiles": "/profiles",
            "api_docs": "/docs"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)