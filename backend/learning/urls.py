from .lesson_submission_views import LessonExerciseSubmitView, LessonExerciseHistoryView, LessonExerciseCheckView
from .lesson_exercise_views import LessonExercisePoolView, LessonPracticeAgainView, LessonExerciseVariantView, LessonExerciseCodeView, LessonExerciseHintView
from .lesson_ai_views import LessonAIView
from .lesson_quiz_views import LessonQuizView, LessonQuizAnswerView, LessonQuizHistoryView
from .exercise_views import GenerateExerciseView, ExerciseHintView, FreePracticeSubmitView, FreePracticeHistoryView
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .management_api import (
    ManageChapterViewSet,
    ManageLessonViewSet,
    ManageLessonPageViewSet,
    ManagePageBlockViewSet,
)
from .views import ChapterListView, LessonDetailView

urlpatterns = [
    path("lessons/<slug:slug>/quiz/", LessonQuizView.as_view(), name="lesson-quiz"),
    path("lessons/<slug:slug>/quiz/history/", LessonQuizHistoryView.as_view(), name="lesson-quiz-history"),
    path("lessons/<slug:slug>/quiz/<int:attempt_id>/questions/<int:number>/answer/", LessonQuizAnswerView.as_view(), name="lesson-quiz-answer"),
    path("lessons/<slug:slug>/exercises/practice-again/", LessonPracticeAgainView.as_view(), name="lesson-practice-again"),
    path(
        "lessons/<slug:slug>/exercises/history/",
        LessonExerciseHistoryView.as_view(),
        name="lesson-exercise-history",
    ),
    path(
        "lessons/<slug:slug>/exercises/<int:slot>/check/",
        LessonExerciseCheckView.as_view(),
        name="lesson-exercise-check",
    ),
    path(
        "lessons/<slug:slug>/exercises/<int:slot>/submit/",
        LessonExerciseSubmitView.as_view(),
        name="lesson-exercise-submit",
    ),
    path(
        "lessons/<slug:slug>/exercises/<int:slot>/hint/",
        LessonExerciseHintView.as_view(),
        name="lesson-exercise-hint",
    ),
    path(
        "lessons/<slug:slug>/exercises/<int:slot>/code/",
        LessonExerciseCodeView.as_view(),
        name="lesson-exercise-code",
    ),
    path(
        "lessons/<slug:slug>/exercises/<int:slot>/variant/",
        LessonExerciseVariantView.as_view(),
        name="lesson-exercise-variant",
    ),
    path(
        "lessons/<slug:slug>/exercises/",
        LessonExercisePoolView.as_view(),
        name="lesson-exercise-pool",
    ),
    path("lessons/<slug:slug>/ai/", LessonAIView.as_view(), name="lesson-ai"),
    path("exercises/<int:exercise_id>/hint/", ExerciseHintView.as_view(), name="exercise-hint"),
    path("exercises/generate/", GenerateExerciseView.as_view(), name="generate-exercise"),
    path("exercises/history/", FreePracticeHistoryView.as_view(), name="free-practice-history"),
    path("exercises/<int:exercise_id>/submit/", FreePracticeSubmitView.as_view(), name="free-practice-submit"),
    path("chapters/", ChapterListView.as_view(), name="chapters"),
    path(
        "lessons/<slug:slug>/",
        LessonDetailView.as_view(),
        name="lesson-detail",
    ),
]


# Keep content-management routes separate from student learning endpoints.
# Every registered viewset independently enforces staff authorization.
management_router = DefaultRouter()
management_router.register(
    "chapters", ManageChapterViewSet, basename="manage-chapters"
)
management_router.register(
    "lessons", ManageLessonViewSet, basename="manage-lessons"
)
management_router.register(
    "pages", ManageLessonPageViewSet, basename="manage-pages"
)
management_router.register(
    "blocks", ManagePageBlockViewSet, basename="manage-blocks"
)

urlpatterns += [
    path("manage/", include(management_router.urls)),
]
