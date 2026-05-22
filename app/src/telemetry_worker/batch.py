import os
import boto3


class BatchCounter:
    def __init__(self):
        self.table = boto3.resource("dynamodb", region_name=os.getenv("AWS_REGION", "us-east-1")).Table(os.environ["DDB_BATCH_TABLE"])
        self.counter_key = os.getenv("BATCH_COUNTER_KEY", "telemetry_batch")

    def next_batch(self) -> int:
        resp = self.table.update_item(
            Key={"counter_name": self.counter_key},
            UpdateExpression="ADD current_batch :inc",
            ExpressionAttributeValues={":inc": 1},
            ReturnValues="UPDATED_NEW",
        )
        return int(resp["Attributes"]["current_batch"])