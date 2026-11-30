class Role:
    ADMIN = "ADMIN"
    GURU = "GURU"
    SISWA = "SISWA"
    DEMO_VIEWER = "DEMO_VIEWER"


USER_ROLES = frozenset(
    {
        Role.ADMIN,
        Role.GURU,
        Role.SISWA,
        Role.DEMO_VIEWER,
    }
)
