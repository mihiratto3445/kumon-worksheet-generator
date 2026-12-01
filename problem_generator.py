"""
AI Problem Generator
Generates math problems based on Kumon level and topic
Supports both OpenAI and OpenRouter.io
"""

import os
import re
from openai import OpenAI
from dotenv import load_dotenv
import topic_problems

load_dotenv()

class ProblemGenerator:
    def __init__(self, model=None):
        # Determine provider
        ai_provider = os.getenv('AI_PROVIDER', 'openrouter').lower()
        
        # Get API key
        if ai_provider == 'openrouter':
            api_key = os.getenv('OPENROUTER_API_KEY') or os.getenv('OPENAI_API_KEY')
            base_url = 'https://openrouter.ai/api/v1'
            default_model = 'openai/gpt-4'
        else:
            api_key = os.getenv('OPENAI_API_KEY')
            base_url = None  # Use default OpenAI URL
            default_model = 'gpt-4'
        
        if not api_key:
            raise ValueError(
                f"{ai_provider.upper()}_API_KEY environment variable is not set. "
                "Please set OPENAI_API_KEY or OPENROUTER_API_KEY in your .env file"
            )
        
        # Initialize OpenAI client (OpenRouter is OpenAI-compatible)
        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url
        )
        
        # Set model - use provided, env variable, or default
        self.model = model or os.getenv('OPENAI_MODEL') or default_model
        self.provider = ai_provider
    
    def generate_problems(self, level, topic, num_problems=10):
        """
        Generate math problems using AI based on Kumon level and topic
        
        Args:
            level: Kumon level (e.g., 'B', 'H')
            topic: Topic within that level (e.g., 'Multiplication tables (1-10)')
            num_problems: Number of problems to generate
            
        Returns:
            List of problem strings
        """
        spec = topic_problems.get_topic(level, topic)
        examples = '\n'.join(spec['examples'])
        prompt = f"""You are generating {num_problems} Kumon-style math problems for Level {level}, topic: {topic}.

The worksheet already prints this instruction above the problems: "{spec['instruction']}"
So every problem must be something a student can answer by following that instruction.

Write the problems in exactly this format (these are examples, do not copy them):
{examples}

CRITICAL REQUIREMENTS:
- Generate ACTUAL, complete, solvable problems with clean answers (whole numbers or simple
  fractions where possible). No placeholders like "Problem 1"
- Follow Kumon's incremental approach: start easy and get slightly harder
- Write EVERY problem on a SINGLE line. Never stack numbers across lines; the worksheet
  layout converts +, - and × of whole numbers into vertical (column) format automatically
- Write exponents with ^, e.g. x^2 or 2^(x + 1); write square roots as √(...)
- For a system of equations, put all its equations on one line separated by " ; "
- Use "___" for a blank the student fills in
- Subtraction of whole numbers must not give a negative answer
- Do NOT repeat the instruction, and add NO numbering, answers, explanations or labels
- Return ONLY the problems, one per line

Generate {num_problems} problems now:"""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are an expert at creating Kumon-style math problems that follow their structured, incremental approach."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=1000
            )
            
            problems_text = response.choices[0].message.content.strip()
            
            problems = clean_ai_lines(problems_text)

            # Top up with generated problems if the AI returned too few
            if len(problems) < num_problems:
                if not problems:
                    print("Warning: AI didn't generate valid problems, using fallback generator")
                problems += self._generate_fallback_problems(level, topic, num_problems - len(problems))
            return problems[:num_problems]

        except Exception as e:
            # Fallback: Generate simple problems if AI fails
            print(f"Error generating problems with AI: {e}")
            return self._generate_fallback_problems(level, topic, num_problems)
    
    def _generate_fallback_problems(self, level, topic, num_problems):
        """Generate solvable problems for the topic without the AI"""
        return topic_problems.generate(level, topic, num_problems)


_NUMBERING_RE = re.compile(r'^\s*(?:[-*•]\s+|\(?\d{1,2}[.)]\s+|\(\d{1,2}\)\s*|problem\s+\d+\s*[:.)-]?\s*)', re.IGNORECASE)
_CHATTER_RE = re.compile(r'^(here|sure|note|example|answer|problems?\b|level\b|topic\b|instruction)', re.IGNORECASE)


def clean_ai_lines(text):
    """Strip numbering, bullets, markdown and chatter from the AI reply, one problem per line"""
    problems = []
    for line in text.split('\n'):
        line = line.strip().strip('`').strip()
        line = line.replace('**', '')  # markdown bold
        line = _NUMBERING_RE.sub('', line).strip()
        if len(line) < 3 or line.endswith(':') or _CHATTER_RE.match(line):
            continue
        if not re.search(r'[\d=∫√●_]', line) and 'lim' not in line:
            continue  # prose, not a problem
        problems.append(line)
    return problems
