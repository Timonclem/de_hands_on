class Ingestor:
    def __init__(self, config: dict) -> None:
        """Initialize a class object"""
        self.source_name = config["source_name"]
        self.id_field = config["id_field"]
        self.numeric_fields = config["numeric_fields"]
        self.primary_metric = config["primary_metric"]
        self.valid = []
        self.rejects = []
        self.records_read = 0
        self.totals_by_field = {}

    def clean_id(self, value: str) -> str:
        """Trims value and uppercase it afterward"""
        return value.strip().upper()
    
    def to_number(self, text: str) -> float | None:
        """Converts a valid text/string number to a float. If not valid, then None"""
        text = text.strip()
        if text.replace(".", "", 1).isdigit():
            return float(text)
        elif text.startswith("-") and text.replace("-", "", 1).replace(".", "", 1).isdigit():
            return float(text)
        else:
            return None
            
    def clean_record(self, rec: dict) -> dict:
        """Return a cleaned copy of one raw record"""
        processed = dict(rec)
        processed[self.id_field] = self.clean_id(rec[self.id_field])
        for field in self.numeric_fields:
            processed[field] = self.to_number(rec.get(field, ""))
        return processed
    
    def validate(self, rec: dict) -> str | None:
        """Validates a record and returns reason if invalid"""
        for field in self.numeric_fields:
            value = rec.get(field)
            if value is None:
                return f"missing/invalid {field}"
            elif value < 0:
                return f"negative {field}"
        return None
    
    def run(self, raw_data: list[dict]) -> None:
        """Cleans raw data, validates processed data and fill object attributes; valid & rejects"""
        self.valid = []
        self.rejects = []
        self.records_read = len(raw_data)
        for rec in raw_data:
            processed_data = self.clean_record(rec=rec)
            validation = self.validate(processed_data)
            if validation is None:
                self.valid.append(processed_data)
            else:
                reject = dict(processed_data)
                reject["reason"] = validation
                self.rejects.append(reject)
        self.totals_by_field = {field: self.total_by_id(field) for field in self.numeric_fields}

    def total_by_id(self, field: str) -> dict[str, float]:
        """Calculate numeric field totals by id"""
        totals = {}
        for rec in self.valid:
            rec_id = rec[self.id_field]
            if rec_id not in totals:
                totals[rec_id] = rec[field]
            else:
                totals[rec_id] += rec[field]
        return totals
    
    def summarize(self) -> dict:
        """Summarizes raw and processed data details"""
        metrics_total = {f"total_{field}": round(sum(totals.values()), 2)
                         for field, totals in self.totals_by_field.items()
                         }
        primary = self.totals_by_field.get(self.primary_metric, {})
        top_id = max(primary, key=primary.get) if primary else None

        final_dict = {
            "records_read": self.records_read,
            "valid": len(self.valid),
            "rejected": len(self.rejects),
            "top_id": top_id
        } | metrics_total

        return final_dict

    def print_report(self) -> None:
        """Print a detailed report of raw and processed data"""
        summary = self.summarize()
        title = self.source_name.replace("_", " ").title()
        print(f"==== {title} Report ====")
        print(f"{'Records read:':<16}{self.records_read}")
        print(f"{'Valid:':<16}{len(self.valid)}")
        print(f"{'Rejected:':<16}{len(self.rejects)}\n")
        for field in self.numeric_fields:
            print(f"{field} by {self.id_field}:")
            for k, v in self.totals_by_field[field].items():
                print(f"  {k:<8} {v:10.2f}")
            print(" ", "-" * 20)
            print(f"  {'Total':<8} {sum(self.totals_by_field[field].values()):10.2f}\n")
        print(f"Top {self.id_field}: {summary['top_id']}")
        print("Rejects:")
        for rec in self.rejects:
            print(f"{rec[self.id_field]:<8} {rec['reason']}")