# KONFIGURASI SISTEM

import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


class Settings:
    """ Menyimpan konfigurasi aplikasi """

    # API Keys
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    SEMANTIC_SCHOLAR_API_KEY: str = os.getenv("SEMANTIC_SCHOLAR_API_KEY", "")

    # API Configuration
    API_TITLE: str = "Chatbot Rekomendasi Judul Tugas Akhir"
    API_DECRIPTION: str = "API untuk mendapatkan rekomendasi judul tugas akhir menggunakan GPT-6 Luna."
    API_VERSION: str = "1.0.0"

    # CROS Settings
    CROS_ORIGINS: list = ["http://localhost:8501/"]

    # OpenAI-compatible Model Settings
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-6-luna")

    @staticmethod
    def get_openai_client():
        """ Membuat OpenAI client """
        try:
            return OpenAI(
                api_key=Settings.OPENAI_API_KEY,
                base_url=Settings.OPENAI_BASE_URL,
            )
        except Exception as e:
            print(f"Konfigurasi OpenAI Error : {e}")
            raise


# Create singleton settings instance
settings = Settings()
