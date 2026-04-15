# Use a lightweight Python base image
FROM python:3.9-slim

# Set working directory inside the container
WORKDIR /app

# Install basic system dependencies for Python
RUN apt-get update && apt-get install -y \
    libffi-dev \
    shared-mime-info \
    nodejs \
    npm \
    && apt-get clean

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

# Install Node.js dependencies and build Tailwind CSS
COPY package*.json ./
RUN npm install
COPY input.css ./src/input.css
COPY ./theme/static /app/theme/static
RUN npm run build

# Expose the port Django runs on
EXPOSE 8000

# Run the application
CMD ["gunicorn", "FMAudit.wsgi:application", "--bind", "0.0.0.0:8000"]
