
from pathlib import Path

from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Float,
    DateTime,
    ForeignKey,
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship


# =====================================================
# DATABASE LOCATION
# =====================================================

PROJECT_FOLDER = Path(__file__).resolve().parents[1]

DATABASE_FOLDER = PROJECT_FOLDER / "data"
DATABASE_FOLDER.mkdir(exist_ok=True)

DATABASE_PATH = DATABASE_FOLDER / "speedbench_online.db"

DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"


# =====================================================
# DATABASE CONNECTION
# =====================================================

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


# =====================================================
# BENCHMARK SUBMISSION TABLE
# =====================================================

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

    submission_date = Column(
        DateTime,
        nullable=False
    )

    measurements = relationship(
        "BenchmarkMeasurement",
        back_populates="submission",
        cascade="all, delete-orphan"
    )


# =====================================================
# BENCHMARK MEASUREMENT TABLE
# =====================================================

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


# =====================================================
# DATABASE INITIALIZATION
# =====================================================

def initialize_database():

    Base.metadata.create_all(bind=engine)

    print("SpeedBench online database initialized!")
    print(f"Database location: {DATABASE_PATH}")


# =====================================================
# DATABASE SESSION
# =====================================================

def get_database():

    database = SessionLocal()

    try:
        yield database

    finally:
        database.close()
