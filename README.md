[![ML client tests](https://github.com/software-students-fall2026/containerized-app-exercise-boolean/actions/workflows/ml-client-tests.yml/badge.svg?branch=main)](https://github.com/software-students-fall2026/containerized-app-exercise-boolean/actions/workflows/ml-client-tests.yml)
[![Web app tests](https://github.com/software-students-fall2026/containerized-app-exercise-boolean/actions/workflows/web-app-tests.yml/badge.svg?branch=main)](https://github.com/software-students-fall2026/containerized-app-exercise-boolean/actions/workflows/web-app-tests.yml)

# Containerized App Exercise - Boolean

# Grocery Barcode Price Comparison App

This application helps grocery shoppers compare product prices by uploading a photo of a product barcode. The system processes the barcode image, identifies the product, retrieves available prices from online sources, and displays the results on a Flask dashboard.

The application uses three Docker containers: a Flask web application, a Python image-processing client, and a MongoDB database. MongoDB stores barcode scan records and their results.

## Team Members

- [Nihal Sundari](https://github.com/nisun05)
- [Nishika Gorla](https://github.com/nishikagorla)
- [Scott Kim](https://github.com/jk8308-jpg)
- [Mosada](https://github.com/mosada2515)
- [Asritha Pannem](https://github.com/scanfasri)

## Requirements

- Docker Desktop with Docker Compose
- Git
- Python 3.14 and Pipenv

## Running the Application

1. Clone the team repository:

   ```bash
   git clone https://github.com/software-students-fall2026/containerized-app-exercise-boolean.git
   cd containerized-app-exercise-boolean
   ```

2. Start Docker Desktop.

3. Build and start all three containers:

   ```bash
   docker compose up --build
   ```

4. Open the Flask dashboard in a browser:

 http://localhost:5001/dashboard

5. Upload a photo of a product barcode using the dashboard.

The machine learning client processes the uploaded barcode image, retrieves product information and available store offers, and saves the results in MongoDB. The dashboard retrieves and displays these results.

To stop the application, press Ctrl+C. To stop containers started in detached mode, run:

```bash
docker compose down
```

## Technologies Used

The web application is built using the Python Flask framework.

- **Python Flask:** Handles the web application's backend, including barcode image uploads, database communication, and retrieving scan results.
- **HTML:** Provides the structure of the dashboard, including upload forms and product information.
- **CSS:** Styles the dashboard and makes the interface easier to use.
- **JavaScript:** Handles interactive features, such as submitting barcode images and displaying scan results without reloading the page.
- **MongoDB:** Stores barcode scans and their results.

Flask is the main web framework. HTML, CSS, and JavaScript are used only for the frontend interface and do not replace the Python Flask backend.

## Docker Containers

The application uses three services configured in `compose.yaml`:

| Service | Purpose |
| --- | --- |
| `mongodb` | Stores uploaded barcode scans and processing results |
| `web-app` | Flask dashboard for uploading images and viewing results |
| `machine-learning-client` | Processes barcode images and retrieves product and price information |

MongoDB uses a persistent Docker volume called `mongodb_data`.

## Environment Variables

The project includes `.env.example` with the following MongoDB settings:

```dotenv
MONGO_URI=mongodb://mongodb:27017/
MONGO_DB_NAME=boolean_barcode
```

Docker Compose already configures these MongoDB values for both Python services.

The hostname `mongodb` is used for communication between Docker containers. Applications running directly on the host computer can use `mongodb://localhost:27017/` instead.

### Optional SerpApi Configuration

The machine learning client can use SerpApi to retrieve additional online shopping offers. A SerpApi key is optional.

To enable it, create a `.env` file in the project root containing:

```dotenv
SERPAPI_KEY=your_serpapi_key_here (This is a placeholder.)
```
## MongoDB Setup

MongoDB is automatically started through Docker Compose.

The database is named `boolean_barcode`, and barcode scan records are stored in the `scans` collection.

No starter data import is required. The application creates scan records when users upload barcode images.

Database records persist in the Docker volume between container restarts.

## Running Tests

The machine learning client and Flask web app have separate Python environments and test suites.

To run the web app tests:

```bash
cd web-app
pipenv sync --dev
pipenv run pytest tests/ -v
```

To run the machine learning client tests, return to the project root and run:

```bash
cd machine-learning-client
pipenv sync --dev
pipenv run pytest tests/ -v
```

Both Python subsystems use Black for formatting and Pylint for linting. GitHub Actions runs automated testing and code-quality checks.

The professor requires at least 80% code coverage for each subsystem, measured using Coverage.py.