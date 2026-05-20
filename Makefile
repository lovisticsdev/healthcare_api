.PHONY: install migrate run test load clean

install:
	pip install -r requirements.txt

migrate:
	python manage.py migrate

run:
	python manage.py runserver

test:
	python manage.py test

load:
	python manage.py load_healthcare_data data/healthcare_dataset.csv --replace

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	find . -type f -name '*.pyc' -delete
	rm -rf staticfiles .pytest_cache
