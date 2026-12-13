# GitHub submission checklist

Repository: https://github.com/Ndiana-Okon/spotter-fuel-optimizer

1. Keep the repository public so the recruiter can review the code.
2. Do not upload `.env`, local database files, virtual environments, or secrets.
3. The provided assessment CSV should be present at `data/fuel-prices-for-be-assessment.csv`.
4. Follow README setup: install dependencies, migrate, and import the fuel-price dataset.
5. Run `python manage.py test` and resolve failures.
6. Start the server, test GET /health/ and POST /api/v1/route-plan/ in Postman.
7. Confirm the response reports OSM stations found and confidently matched CSV prices. If no stations match a test route, do not claim the route's fuel stops were verified.
8. Record a Loom video using `LOOM_SCRIPT.md` and keep it under five minutes.
9. Paste the GitHub repository URL and Loom share URL into the Spotter questionnaire.
