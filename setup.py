from setuptools import setup, find_packages

setup(
    name="cmo-tech-transfer",
    version="1.2.0",
    description=(
        "CMO Technical Transfer Documentation & Gap Analysis Toolkit — "
        "structured Python toolkit for managing pharmaceutical technical "
        "transfer packages between sending and receiving CMO sites."
    ),
    author="Shubham Nehate",
    author_email="shubhamnehate@gmail.com",
    url="https://github.com/shubhamnehate/cmo-tech-transfer",
    packages=find_packages(exclude=["tests*"]),
    include_package_data=True,
    package_data={
        "": ["data/sample_data/*.csv", "config/*.yaml"],
    },
    python_requires=">=3.9",
    install_requires=[
        "pandas>=2.1.0",
        "openpyxl>=3.1.2",
        "reportlab>=4.1.0",
        "streamlit>=1.35.0",
        "pyyaml>=6.0.1",
    ],
    entry_points={
        "console_scripts": [
            "cmo-tt=main:main",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Science/Research",
        "Topic :: Scientific/Engineering :: Chemistry",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
    keywords=[
        "pharmaceutical", "CMO", "technical transfer", "gap analysis",
        "ICH Q9", "risk management", "GMP", "quality"
    ],
)
