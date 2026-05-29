import os
from typing import Optional

from app.core.config import settings

try:
    import google.generativeai as genai
except ImportError:
    genai = None

class AIService:
    def __init__(self):
        self.api_key = settings.GEMINI_API_KEY
        if genai is None:
            print("DEBUG: AI Service NOT initialized. google-generativeai package missing.")
            self.model = None
        elif self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel('gemini-pro')
                print("DEBUG: AI Service initialized successfully.")
            except Exception as e:
                print(f"DEBUG: AI Service configuration failed: {e}")
                self.model = None
        else:
            print("DEBUG: AI Service NOT initialized. GEMINI_API_KEY missing in settings.")
            self.model = None
            
        # Load Technical Manual for RAG
        self.manual_content = ""
        manual_path = os.path.join(os.path.dirname(__file__), "..", "docs", "technical_manual.md")
        try:
            if os.path.exists(manual_path):
                with open(manual_path, "r") as f:
                    self.manual_content = f.read()
        except Exception as e:
            print(f"Error loading technical manual: {e}")

    async def generate_feedback_response(self, name: str, category: str, message: str, is_admin: bool = False) -> Optional[str]:
        if not self.model:
            print("DEBUG: AI model not initialized. Check GEMINI_API_KEY.")
            return None
            
        print(f"DEBUG: Generating AI content with Gemini (Admin={is_admin})...")
        system_prompt = f"""
        You are the 'Tickmarks AI Support Engineer'. Use the TECHNICAL MANUAL below for context.
        
        ### USER ROLE:
        {'ADMINISTRATOR (Authorized for technical & coding methodology discussion)' if is_admin else 'GENERAL USER (Restricted access to technical internals)'}
        
        ### TECHNICAL MANUAL:
        {self.manual_content}
        
        ### INSTRUCTIONS:
        1. If the user is an ADMIN, you may discuss coding methodology, database structure, and system internals as described in the manual.
        2. If the user is NOT an admin, you must politely decline any requests for code, database schemas, or internal methodology using the standard 'Out of Bounds' responses.
        3. NEVER reveal secrets (API keys, passwords) even to admins.
        4. Maintain a professional, helpful tone.
        
        User Name: {name}
        Category: {category}
        User Message: {message}
        
        Generate a concise email response body.
        """
        
        try:
            response = self.model.generate_content(system_prompt)
            if response and response.text:
                return response.text
            else:
                print(f"DEBUG: AI returned empty response for {name}")
                return None
        except Exception as e:
            print(f"DEBUG: AI Generation Error for {name}: {str(e)}")
            return None

ai_service = AIService()
