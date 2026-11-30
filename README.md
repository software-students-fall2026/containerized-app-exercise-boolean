[![Lint](https://github.com/software-students-fall2026/containerized-app-exercise-boolean/actions/workflows/lint.yml/badge.svg?branch=main)](https://github.com/software-students-fall2026/containerized-app-exercise-boolean/actions/workflows/lint.yml)
[![ML client tests](https://github.com/software-students-fall2026/containerized-app-exercise-boolean/actions/workflows/ml-client-tests.yml/badge.svg?branch=main)](https://github.com/software-students-fall2026/containerized-app-exercise-boolean/actions/workflows/ml-client-tests.yml)
[![Web app tests](https://github.com/software-students-fall2026/containerized-app-exercise-boolean/actions/workflows/web-app-tests.yml/badge.svg?branch=main)](https://github.com/software-students-fall2026/containerized-app-exercise-boolean/actions/workflows/web-app-tests.yml)

# Grocery Barcode Price Comparison App

This application helps grocery shoppers compare product prices by uploading a photo of a product barcode. The system processes the barcode image, identifies the product, retrieves available prices from online sources, and displays the results on a Flask dashboard.

The application uses three Docker containers: a Flask web application, a Python image-processing client, and a MongoDB database. MongoDB stores barcode scan records and their results.

## Team Members

- [Nihal Sundari](https://github.com/nisun05)
- [Nishika Gorla](https://github.com/nishikagorla)
- [Scott Kim](https://github.com/jk8308-jpg)
- [Miki Osada](https://github.com/mosada2515)
- [Asritha Pannem](https://github.com/scanfasri)

## Requirements

- Docker with Docker Compose
- Git
- Python 3.14 and Pipenv (for running tests locally)
- A camera, such as a phone camera, and a product barcode to photograph

## Running the Application

1. Clone the team repository:

   ```bash
   git clone https://github.com/software-students-fall2026/containerized-app-exercise-boolean.git
   cd containerized-app-exercise-boolean
   ```

2. Start Docker Desktop on macOS or Windows, or Docker Engine on Linux.

3. Build and start all three containers:

   ```bash
   docker compose up --build
   ```

4. Open the [Flask dashboard](http://localhost:5001/dashboard) on the computer running Docker.

5. Take a clear photo of a product barcode with a camera and upload it to the dashboard. Optionally enter the price you see in the store, then click on Scan Barcode.

The machine learning client processes the uploaded barcode image, retrieves product information and available store offers, and saves the results in MongoDB. The dashboard retrieves and displays these results. If you entered a price and online offers are available, the dashboard compares your price with the lowest online offer.

To stop the containers, Press `Ctrl+C` in the terminal where the app is running. To remove the stopped containers, run the following command from the repository root:

```bash
docker compose down
```

## Technologies Used

- **Web app:** Flask handles barcode uploads and serves scan results. The dashboard uses HTML, CSS, and JavaScript to submit scans and display results without reloading the page.
- **Machine learning client:** The Python client uses Pillow to open uploaded photos and ZXing-C++ to decode barcodes. It looks up products with UPCitemdb and falls back to Open Food Facts for product details. If no usable store offers are found, it can use SerpApi when an API key is configured.
- **Database:** MongoDB stores scan photos and results. The web app and machine learning client both connect to it using PyMongo.
- **Container setup:** Docker Compose starts the web app, machine learning client, and MongoDB together.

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

The app runs with the default settings. If UPCitemdb has no usable store offers, the client can use SerpApi to look for offers.

To enable SerpApi, copy [.env.example](.env.example) to `.env` in the project root. Add or update the line below in `.env`, replacing the placeholder with your SerpApi key. Then run `docker compose up --build`.

```dotenv
SERPAPI_KEY=your_serpapi_key_here
```

`.env` is ignored by Git. Keep the real key there.

## MongoDB Setup

MongoDB is automatically started through Docker Compose.

The database is named `boolean_barcode`, and barcode scan records are stored in the `scans` collection.

No starter data import is required. The application creates scan records when users upload barcode images.

Database records persist in the Docker volume between container restarts.

## Running Tests

The machine learning client and Flask web app have separate Python environments and test suites.

From the repository root, run the web app tests:

```bash
cd web-app
pipenv sync --dev
pipenv run python -m pytest tests/ -v
```

From `web-app`, switch to the machine learning client and run its tests.

```bash
cd ../machine-learning-client
pipenv sync --dev
pipenv run python -m pytest tests/ -v
```

Both Python subsystems use Black for formatting and Pylint for linting. GitHub Actions runs automated testing and code-quality checks.