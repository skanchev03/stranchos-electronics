# strancho's electronics

A Django-based e-commerce platform for electronics and gaming products. The project provides product browsing, inventory management, shopping cart functionality, order processing, discount coupons and online payments.

## Features

### User Accounts
- User registration, login and logout
- User profiles
- Saved delivery addresses
- Password change and password reset

### Product Catalog
- Product categories and brands
- Product details, images and specifications
- Dynamic product specifications
- Product search
- Filtering by brand, price and product specifications
- Product sorting
- Product comparison

### Wishlist and Reviews
- Personal wishlists
- Add and remove products from wishlists
- Product reviews and ratings
- Review creation, editing and deletion

### Shopping Cart and Checkout
- Session-based shopping cart
- Quantity management
- Stock availability validation
- Saved delivery address selection
- Manual delivery address entry
- Checkout process

### Orders and Inventory
- Order creation and management
- Order status tracking
- Stock reservations
- Inventory movements
- Automatic expiration of pending orders
- Order confirmation emails

### Promotions
- Percentage-based coupons
- Fixed-amount coupons
- Coupon validity periods
- Minimum order amounts
- Maximum discount limits
- Global and per-user usage limits

### Payments
- Stripe Checkout integration
- Payment status tracking
- Stripe webhook handling
- Payment confirmation and failure handling

### Recommendations
- Recently viewed products
- Product recommendations based on categories and brands
- Redis caching

### Internationalization
- Bulgarian and English language support
- Translated product, category and brand information
- Language switching

## Technologies

| Technology | Purpose |
|---|---|
| Python 3.14 | Backend programming language |
| Django 6.1.3 | Web framework |
| PostgreSQL 18 | Relational database |
| Redis 8 | Caching and message broker |
| Celery 5.7 | Asynchronous and scheduled tasks |
| Stripe 17.1 | Online payment processing |
| HTML5 | Page structure |
| CSS3 | Styling |
| JavaScript | Client-side functionality |

## Project Structure

The project is organized into Django applications:

```text
stranchos-electronics/
│
├── accounts/       # User accounts, profiles and addresses
├── cart/           # Shopping cart and checkout
├── catalog/        # Products, categories, brands and comparison
├── inventory/      # Stock management and stock movements
├── orders/         # Order processing and management
├── payments/       # Stripe payment integration
├── promotions/     # Discount coupons and coupon usage
├── reviews/        # Product reviews and ratings
├── wishlist/       # User wishlists
│
├── locale/         # Translation files
├── media/          # Uploaded media files
├── static/         # Static assets
├── templates/      # Shared templates
│
├── manage.py
├── requirements.txt
└── .env.example
```

## Requirements

Before installing the project, make sure you have:

- Python 3.14
- PostgreSQL 18
- Redis 8
- Git
- A Stripe account for payment integration

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/skanchev03/stranchos-electronics.git
cd stranchos-electronics
```

### 2. Create a virtual environment

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root, using `.env.example` as a template.

Configure your Django secret key, database credentials, Redis URLs and Stripe credentials.

```env
SECRET_KEY=replace-with-your-secret-key
DEBUG=True

DB_NAME=stranchos_electronics
DB_USER=your_database_user
DB_PASSWORD=your_database_password
DB_HOST=localhost
DB_PORT=5432

CELERY_BROKER_URL=redis://127.0.0.1:6379/0
CELERY_RESULT_BACKEND=redis://127.0.0.1:6379/1

STRIPE_SECRET_KEY=
STRIPE_PUBLISHABLE_KEY=
STRIPE_WEBHOOK_SECRET=

DJANGO_CACHE_URL=redis://127.0.0.1:6379/2
```

Never commit your actual `.env` file or expose your Stripe credentials.

### 5. Configure PostgreSQL

Create a PostgreSQL database matching the `DB_NAME` value in your `.env` file.

For example:

```sql
CREATE DATABASE stranchos_electronics;
```

Make sure the database user has the necessary privileges.

### 6. Apply migrations

```powershell
python manage.py migrate
```

### 7. Create an administrator

```powershell
python manage.py createsuperuser
```

### 8. Start the development server

```powershell
python manage.py runserver
```

The application will be available at:

http://127.0.0.1:8000/

## Redis and Celery

Redis is used as the Celery message broker and Django cache backend.

Start a Redis server before using features that depend on Redis.

If using Docker:

```powershell
docker run -d --name strancho-redis -p 6379:6379 redis:8
```

Start the Celery worker in a separate terminal:

```powershell
celery -A stranchos_electronics worker -l info --pool=solo
```

Start Celery Beat in another terminal:

```powershell
celery -A stranchos_electronics beat -l info
```

Celery handles asynchronous tasks such as order confirmation emails and scheduled expiration of pending orders.

## Stripe Configuration

The project uses Stripe Checkout for online payments.

1. Create a Stripe account.
2. Obtain your API keys from the Stripe Dashboard.
3. Configure `STRIPE_SECRET_KEY` and `STRIPE_PUBLISHABLE_KEY` in `.env`.
4. Configure the webhook signing secret using `STRIPE_WEBHOOK_SECRET`.

For local webhook testing, Stripe CLI can forward events to:

```text
http://localhost:8000/payments/webhook/
```

The application handles checkout completion, asynchronous payment success and failure, and expired checkout sessions.

## Internationalization

The application supports:

- English
- Bulgarian

Users can switch between languages through the language selector.

Product, category and brand information is stored using separate translations.

## Admin Panel

The Django administration interface is available at:

http://127.0.0.1:8000/admin/

Log in using the superuser credentials created during installation.

The administration panel provides access to the application's management functionality, including products, inventory, users, orders and payments.

## License

This project was developed as an individual educational project for the SoftUni Django Advanced course.
