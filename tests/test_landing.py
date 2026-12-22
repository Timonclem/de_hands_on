from src.landing import write_json_lines

def test_write_json_lines_does_not_overwrite(tmp_path):
    path = str(tmp_path / "f.json")
    write_json_lines([{"a": 1}], path)
    write_json_lines([{"a": 2}], path)              # second write should be skipped
    assert open(path).read().strip() == '{"a": 1}'