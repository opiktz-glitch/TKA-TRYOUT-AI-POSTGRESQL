import React from 'react';

export default function QuestionFilters({
  search, setSearch, subjectFilter, setSubjectFilter, subjects, showAdvancedFilter, setShowAdvancedFilter, difficultyFilter, setDifficultyFilter, faseFilter, setFaseFilter, kelasFilter, setKelasFilter, materiFilter, setMateriFilter, questionTypeFilter, setQuestionTypeFilter, statusFilter, setStatusFilter, explanationFilter, setExplanationFilter, hasImageFilter, setHasImageFilter, DIFFICULTIES
}) {
  return (
            <div className="question-filter management-list-filter">
              <div className="question-filter-row question-filter-row-primary">
                <div className="filter-group">
                  <input
                    type="text"
                    placeholder="Cari pertanyaan..."
                    className="search-input"
                    aria-label="Cari soal"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                </div>

                <div className="filter-group">
                  <select
                    value={subjectFilter}
                    onChange={(e) => setSubjectFilter(e.target.value)}
                    className="search-input"
                    aria-label="Filter mata pelajaran"
                  >
                    <option value="">Semua Mata Pelajaran</option>

                    {subjects.map((subject) => (
                      <option key={subject.id} value={subject.id}>
                        {subject.code} - {subject.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <button
                type="button"
                className="filter-advanced-toggle"
                onClick={() => setShowAdvancedFilter((prev) => !prev)}
              >
                Filter lanjutan {showAdvancedFilter ? "▴" : "▾"}
              </button>

              <div
                className={`question-filter-row question-filter-row-advanced${
                  showAdvancedFilter ? " is-open" : ""
                }`}
              >
                <div className="filter-group">
                  <select
                    value={questionTypeFilter}
                    onChange={(e) => setQuestionTypeFilter(e.target.value)}
                    className="search-input"
                    aria-label="Filter jenis soal"
                  >
                    <option value="">Semua Jenis Soal</option>
                    <option value="MULTIPLE_CHOICE">Pilihan Ganda</option>
                    <option value="MULTIPLE_RESPONSE">Pilihan Ganda Kompleks</option>
                    <option value="TRUE_FALSE">Benar / Salah</option>
                  </select>
                </div>

                <div className="filter-group">
                  <select
                    value={difficultyFilter}
                    onChange={(e) => setDifficultyFilter(e.target.value)}
                    className="search-input"
                    aria-label="Filter tingkat kesulitan"
                  >
                    <option value="">Semua Tingkat</option>

                    {DIFFICULTIES.map((difficulty) => (
                      <option key={difficulty.value} value={difficulty.value}>
                        {difficulty.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="filter-group">
                  <select
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                    className="search-input"
                    aria-label="Filter status soal"
                  >
                    <option value="">Semua Status</option>

                    <option value="ACTIVE">Aktif</option>

                    <option value="INACTIVE">Tidak Aktif</option>
                  </select>
                </div>

                <div className="filter-group">
                  <select
                    value={explanationFilter}
                    onChange={(e) => setExplanationFilter(e.target.value)}
                    className="search-input"
                    aria-label="Filter kelengkapan penjelasan"
                  >
                    <option value="">Semua Penjelasan</option>

                    <option value="COMPLETE">Lengkap</option>

                    <option value="INCOMPLETE">Belum Lengkap</option>
                  </select>
                </div>

                <div className="filter-group">
                  <select
                    value={hasImageFilter}
                    onChange={(e) => setHasImageFilter(e.target.value)}
                    className="search-input"
                    aria-label="Filter gambar"
                  >
                    <option value="">Semua Gambar</option>

                    <option value="WITH_IMAGE">Ada Gambar</option>

                    <option value="WITHOUT_IMAGE">Tanpa Gambar</option>
                  </select>
                </div>

                <div className="filter-group">
                  <select
                    value={faseFilter}
                    onChange={(e) => setFaseFilter(e.target.value)}
                    className="search-input"
                    aria-label="Filter fase"
                  >
                    <option value="">Semua Fase</option>
                    <option value="Fase A">Fase A (Kls 1-2)</option>
                    <option value="Fase B">Fase B (Kls 3-4)</option>
                    <option value="Fase C">Fase C (Kls 5-6)</option>
                  </select>
                </div>

                <div className="filter-group">
                  <select
                    value={kelasFilter}
                    onChange={(e) => setKelasFilter(e.target.value)}
                    className="search-input"
                    aria-label="Filter kelas"
                  >
                    <option value="">Semua Kelas</option>
                    <option value="Kelas 1">Kelas 1</option>
                    <option value="Kelas 2">Kelas 2</option>
                    <option value="Kelas 3">Kelas 3</option>
                    <option value="Kelas 4">Kelas 4</option>
                    <option value="Kelas 5">Kelas 5</option>
                    <option value="Kelas 6">Kelas 6</option>
                    <option value="Kelas 1-2">Kelas 1-2</option>
                    <option value="Kelas 3-4">Kelas 3-4</option>
                    <option value="Kelas 5-6">Kelas 5-6</option>
                  </select>
                </div>

                <div className="filter-group">
                  <input
                    type="text"
                    placeholder="Filter materi..."
                    className="search-input"
                    aria-label="Filter materi"
                    value={materiFilter}
                    onChange={(e) => setMateriFilter(e.target.value)}
                  />
                </div>
              </div>
            </div>

  );
}
