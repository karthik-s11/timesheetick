import os
import google.generativeai as genai
from typing import Optional

class AIService:
    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY")
        if self.api_key:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel('gemini-pro')
        else:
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
            return response.text
        except Exception as e:
            print(f"AI Generation Error: {e}")
            return None

ai_service = AIService()
