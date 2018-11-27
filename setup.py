import sys
from setuptools import setup, find_packages


setup(
    name='invoicer',
    version='0.1.0',
    description='create invoices from json data and HTML template',
    long_description=open("README.md").read(),
    url='',
    author='Daniel Hiepler',
    author_email='d-invoicer@coderdu.de',
    license='MIT',
    keywords='invoice template json html',
    py_modules=['invoicer'],
    install_requires=[
        'click',
        'jinja2'
    ],
    packages=find_packages(exclude=['tests*']),
    entry_points={
        'console_scripts': [
            'invoicer=invoicer.cli:invoicer',
        ]
    }
)
