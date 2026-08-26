from chatbot_rag.documents.chunking import SourceBlock, chunk_blocks


def test_chunks_keep_page_metadata_and_overlap() -> None:
    blocks = [SourceBlock(text=" ".join(f"word{i}" for i in range(900)), page=7)]

    chunks = chunk_blocks(
        blocks,
        tokenizer=str.split,
        target_tokens=700,
        overlap_tokens=100,
    )

    assert len(chunks) == 2
    assert chunks[0].page == 7
    assert chunks[0].text.split()[-100:] == chunks[1].text.split()[:100]
