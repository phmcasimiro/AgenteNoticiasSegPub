from pydantic import BaseModel, ConfigDict
from datetime import datetime

class NewsItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    url: str
    publishedAt: datetime
    source: str
    snippet: str
    language: str = "pt"
