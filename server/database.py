
import os
from pathlib import Path

from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Float,
    DateTime,
    ForeignKey,
    inspect,
    text,
)
from sqlalchemy.orm import (
    declarative_base,
    sessionmaker,
    relationship,
)


PROJECT_FOLDER = Path(__file__).resolve().parents[1]

# Use PostgreSQL on Render.
# Use SQLite automatically for local development.
DATABASE_URL = os.getenv("DATABASE_URL")

if DATABASE_URL:
    # Render may provide a postgres:// URL.
    # SQLAlchemy with psycopg uses postgresql+psycopg://.
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace(
            "postgres://",
            "postgresql+psycopg://",
            1
        )

    elif DATABASE_URL.startswith("postgresql://"):
        DATABASE_URL = DATABASE_URL.replace(
            "postgresql://",
            "postgresql+psycopg://",
            1
        )

    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
    )

else:
    DATABASE_FOLDER = PROJECT_FOLDER / "data"
    DATABASE_FOLDER.mkdir(exist_ok=True)

    DATABASE_PATH = DATABASE_FOLDER / "speedbench_online.db"

    DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"

    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
    )


SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


class BenchmarkSubmission(Base):

    __tablename__ = "benchmark_submissions"

    id = Column(Integer, primary_key=True, index=True)

    cpu_name = Column(String, nullable=False, index=True)

    physical_cores = Column(Integer, nullable=False)
    logical_threads = Column(Integer, nullable=False)
    total_ram_gb = Column(Float, nullable=False)

    benchmark_version = Column(String, nullable=False)

    execution_mode = Column(
        String,
        nullable=False,
        default="Single-threaded"
    )

    input_pattern = Column(
        String,
        nullable=False,
        default="random"
    )

    submission_date = Column(
        DateTime,
        nullable=False
    )

    measurements = relationship(
        "BenchmarkMeasurement",
        back_populates="submission",
        cascade="all, delete-orphan"
    )


class BenchmarkMeasurement(Base):

    __tablename__ = "benchmark_measurements"

    id = Column(Integer, primary_key=True, index=True)

    submission_id = Column(
        Integer,
        ForeignKey("benchmark_submissions.id"),
        nullable=False
    )

    dataset_size = Column(Integer, nullable=False)

    algorithm = Column(String, nullable=False)

    time_ms = Column(Float, nullable=False)

    submission = relationship(
        "BenchmarkSubmission",
        back_populates="measurements"
    )


def initialize_database():

    Base.metadata.create_all(bind=engine)
    columns = {
        column["name"]
        for column in inspect(engine).get_columns("benchmark_submissions")
    }

    if "input_pattern" not in columns:
        with engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE benchmark_submissions "
                "ADD COLUMN input_pattern VARCHAR NOT NULL DEFAULT 'random'"
            ))

    print("SpeedBench online database initialized!")
    print(f"Database type: {engine.dialect.name}")


def get_database():

    database = SessionLocal()

    try:
        yield database

    finally:
        database.close()
