import QuestionImage from "./QuestionImage";

// =====================================================
// TAMPILAN KONTEN SOAL BERSAMA
//
// Urutan standar:
//   1. stimulus_text (opsional: perintah / deskripsi / bacaan)
//   2. Gambar (jika image_position !== "AFTER_QUESTION")
//   3. question_text (pertanyaan inti)
//   4. Gambar (jika image_position === "AFTER_QUESTION")
// =====================================================

function QuestionContent({
  question,
  imageId,
  questionNumber,
  imageAlt = "Gambar soal",
  imageClassName = "",
  textClassName = "",
  textStyle,
  imageWrapperStyle,
}) {
  if (!question) {
    return null;
  }

  const resolvedImageId = imageId ?? question.question_id ?? question.id;
  const position = question.image_position || "AFTER_STIMULUS";
  const stimulus = (question.stimulus_text || "").trim();

  const imageBlock = question.has_image && resolvedImageId ? (
    <div className="question-image-box" style={imageWrapperStyle}>
      <QuestionImage
        questionId={resolvedImageId}
        alt={imageAlt}
        className={imageClassName}
      />
    </div>
  ) : null;

  const textBlock = (
    <div
      className={textClassName}
      style={{ whiteSpace: "pre-wrap", textAlign: "left", ...textStyle }}
    >
      {questionNumber !== undefined && questionNumber !== null && (
        <span className="review-print-number">{questionNumber}.</span>
      )}
      <span>{question.question_text}</span>
    </div>
  );

  return (
    <>
      {stimulus && (
        <div className="question-stimulus-box">{stimulus}</div>
      )}
      {position === "AFTER_QUESTION" ? (
        <>
          {textBlock}
          {imageBlock}
        </>
      ) : (
        <>
          {imageBlock}
          {textBlock}
        </>
      )}
    </>
  );
}

export default QuestionContent;
