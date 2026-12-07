from agent import storage

def make_source(pages=None,sid="S-0001"):
    pages=pages or [{"page":1,"text":"Текст источника для тестов."}]
    record={"id":sid,"filename":"fixture.pdf","total_pages":len(pages),"pages":pages}
    storage.save_source_record(record); storage.set_current_source(sid); return record
