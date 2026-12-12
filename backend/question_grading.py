from fastapi import HTTPException


def grade_question_answer(question, options: list, selected_option: str) -> tuple[bool, list[str]]:
    """Nilai jawaban soal (PG, PG Kompleks, Benar/Salah) dan kembalikan kunci jawaban."""
    cleaned = (selected_option or "").strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="Jawaban harus dipilih.")

    options_by_code = {option.option_code: option for option in options}
    correct_codes = sorted(option.option_code for option in options if option.is_correct)

    if question.question_type == "TRUE_FALSE":
        selected_map: dict[str, bool] = {}
        for part in cleaned.split(","):
            pieces = part.split(":", 1)
            if len(pieces) != 2 or pieces[1] not in {"T", "F"}:
                raise HTTPException(
                    status_code=400,
                    detail="Format jawaban Benar/Salah tidak valid.",
                )
            if pieces[0] in selected_map:
                raise HTTPException(
                    status_code=400,
                    detail="Jawaban pernyataan tidak boleh ganda.",
                )
            selected_map[pieces[0]] = pieces[1] == "T"
        if set(selected_map) != set(options_by_code):
            raise HTTPException(
                status_code=400,
                detail="Jawab semua pernyataan terlebih dahulu.",
            )
        is_correct = all(
            selected_map[code] == option.is_correct
            for code, option in options_by_code.items()
        )
        correct_answers = [
            f"{option.option_code}: "
            f"{question.true_label if option.is_correct else question.false_label}"
            for option in sorted(options, key=lambda item: item.option_code)
        ]
        return is_correct, correct_answers

    if question.question_type == "MULTIPLE_RESPONSE":
        selected_codes = cleaned.split(",")
        if (
            len(set(selected_codes)) != len(selected_codes)
            or any(code not in options_by_code for code in selected_codes)
        ):
            raise HTTPException(status_code=400, detail="Pilihan jawaban tidak valid.")
        return set(selected_codes) == set(correct_codes), correct_codes

    if cleaned not in options_by_code:
        raise HTTPException(status_code=400, detail="Pilihan jawaban tidak valid.")
    return cleaned in correct_codes, correct_codes
