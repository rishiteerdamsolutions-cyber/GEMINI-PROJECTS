import os
import time
import json
import base64
import pyautogui
import logging
import requests

logger = logging.getLogger(__name__)

class LiveInstructorAPI:
    def __init__(self, api_key="AIzaSyCrcpU5jOZGABBOvYlx9UBzNlevEpmhm7s"):
        self.api_key = api_key
        self.model = "gemini-1.5-flash"
        self.api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"

    def take_screenshot_base64(self):
        """Captures the screen and returns it as a base64 encoded string."""
        screenshot_path = "temp_rekky_screenshot.png"
        pyautogui.screenshot(screenshot_path)
        
        with open(screenshot_path, "rb") as image_file:
            encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
            
        # Clean up
        if os.path.exists(screenshot_path):
            os.remove(screenshot_path)
            
        return encoded_string

    def ask_instructor_for_fix(self, expected_element, found_element):
        """
        Sends the screenshot to Gemini 1.5 Flash and asks how many Tabs are needed
        to get from the `found_element` to the `expected_element`.
        """
        base64_image = self.take_screenshot_base64()
        
        prompt = f"""
        You are an expert UI automation assistant acting as a Live Instructor.
        My automation agent is navigating a webpage using ONLY the 'Tab' key.
        
        It expected to land on an element containing the text: "{expected_element}".
        Instead, because of a UI change (like a popup or ad), it landed on an element containing: "{found_element}".
        
        Look at the attached screenshot. 
        1. Find where the current focus is (usually indicated by a focus ring around "{found_element}").
        2. Find where the "{expected_element}" element is on the screen.
        3. Estimate how many extra 'Tab' key presses are required to move focus from the current element to the expected element.
        
        Return ONLY a JSON object in this exact format, with no markdown formatting or other text:
        {{"tabs_needed": 1, "reason": "explanation of what the obstacle was"}}
        """

        payload = {
            "contents": [{
                "parts": [
                    {"text": prompt},
                    {
                        "inline_data": {
                            "mime_type": "image/png",
                            "data": base64_image
                        }
                    }
                ]
            }]
        }

        headers = {'Content-Type': 'application/json'}

        try:
            logger.info("Taking screenshot and asking Gemini 1.5 Flash for instructions...")
            response = requests.post(self.api_url, headers=headers, json=payload)
            response.raise_for_status()
            
            data = response.json()
            response_text = data['candidates'][0]['content']['parts'][0]['text']
            
            # Clean up the response if the model accidentally included markdown block
            response_text = response_text.replace("```json", "").replace("```", "").strip()
            
            result = json.loads(response_text)
            logger.info(f"Live Instructor Response: {result}")
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to communicate with Live Instructor AI: {e}")
            if 'response' in locals():
                logger.error(f"API Error Details: {response.text}")
            return {"tabs_needed": 0, "reason": "API Failure"}
