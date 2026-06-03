from pydantic import BaseModel, Field


class UploadData(BaseModel):
    task_id: str = Field(alias="taskId")
    status: str

    model_config = {"populate_by_name": True}


class TaskData(BaseModel):
    task_id: str = Field(alias="taskId")
    filename: str
    status: str
    progress: int
    result_url: str | None = Field(default=None, alias="resultUrl")
    error_msg: str | None = Field(default=None, alias="errorMsg")

    model_config = {"populate_by_name": True}
