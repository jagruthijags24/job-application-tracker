"""App configuration."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "applications.db"
EXCEL_EXPORT_PATH = DATA_DIR / "job_applications.xlsx"

# Gmail: fetch from ATS domains + company career domains (e.g. Visa) + subject-based application phrases
GMAIL_QUERY = (
    "(from:workday.com OR from:greenhouse.io OR from:smartrecruiters.com OR from:lever.co OR from:icims.com "
    "OR from:taleo.net OR from:myworkdayjobs.com OR from:applytojob.com OR from:jobvite.com "
    "OR from:brassring.com OR from:ultipro.com OR from:successfactors.com "
    "OR from:visa.com OR from:jobs.visa.com OR from:careers.visa.com "
    "OR subject:\"application received\" OR subject:\"thank you for applying\" OR subject:\"we received your application\" "
    "OR subject:\"your application\" OR subject:\"application submitted\" OR subject:\"application status\")"
)

# Optional OpenAI for parsing (set OPENAI_API_KEY in .env)
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
