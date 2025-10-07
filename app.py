import os
from flask import Flask, render_template, request
from dotenv import load_dotenv

from config import get_settings
from weather_service import get_current_weather, get_five_day_forecast


def create_app() -> Flask:
    # Load environment variables from .env if present (dev convenience)
    load_dotenv()

    app = Flask(__name__)

    settings = get_settings()

    @app.route("/")
    def index():
        city_query = request.args.get("city", "").strip()
        error_message = None
        current_weather = None
        forecast_days = None

        if city_query:
            try:
                current_weather = get_current_weather(city_query, settings.api_key, settings.provider)
                forecast_days = get_five_day_forecast(city_query, settings.api_key, settings.provider)
            except Exception as exc:  # Intentionally broad to present a friendly message
                error_message = str(exc)

        return render_template(
            "index.html",
            city=city_query,
            error=error_message,
            current=current_weather,
            forecast=forecast_days,
            provider=settings.provider,
        )

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)


