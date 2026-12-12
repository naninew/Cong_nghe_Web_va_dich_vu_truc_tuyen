import { createRouter, createWebHistory } from 'vue-router';
import { ACCESS_TOKEN_KEY } from '../api/client';
import AnalyticsView from '../views/AnalyticsView.vue';
import CardBrowserView from '../views/CardBrowserView.vue';
import DashboardView from '../views/DashboardView.vue';
import DeckStatsView from '../views/DeckStatsView.vue';
import KnowledgeNetworkView from '../views/KnowledgeNetworkView.vue';
import LibraryView from '../views/LibraryView.vue';
import LoginView from '../views/LoginView.vue';
import ProfileView from '../views/ProfileView.vue';
import QuizGameView from '../views/QuizGameView.vue';
import QuizResultView from '../views/QuizResultView.vue';
import RegisterView from '../views/RegisterView.vue';
import StudyView from '../views/StudyView.vue';

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      redirect: '/dashboard',
    },
    {
      path: '/login',
      name: 'login',
      component: LoginView,
      meta: { guestOnly: true },
    },
    {
      path: '/register',
      name: 'register',
      component: RegisterView,
      meta: { guestOnly: true },
    },
    {
      path: '/dashboard',
      name: 'dashboard',
      component: DashboardView,
      meta: { requiresAuth: true },
    },
    {
      path: '/library',
      name: 'library',
      component: LibraryView,
      meta: { requiresAuth: true },
    },
    {
      path: '/browse',
      name: 'browse',
      component: CardBrowserView,
      meta: { requiresAuth: true },
    },
    {
      path: '/study',
      name: 'study',
      component: StudyView,
      meta: { requiresAuth: true },
    },
    {
      path: '/games',
      name: 'games',
      component: QuizGameView,
      meta: { requiresAuth: true },
    },
    {
      path: '/games/result',
      name: 'games-result',
      component: QuizResultView,
      meta: { requiresAuth: true },
    },
    {
      path: '/analytics',
      name: 'analytics',
      component: AnalyticsView,
      meta: { requiresAuth: true },
    },
    {
      path: '/decks/:id/stats',
      name: 'deck-stats',
      component: DeckStatsView,
      meta: { requiresAuth: true },
    },
    {
      path: '/decks/:id/network',
      name: 'deck-network',
      component: KnowledgeNetworkView,
      meta: { requiresAuth: true },
    },
    {
      path: '/profile',
      name: 'profile',
      component: ProfileView,
      meta: { requiresAuth: true },
    },
  ],
});

router.beforeEach((to, _from, next) => {
  const token = localStorage.getItem(ACCESS_TOKEN_KEY);

  if (to.meta.requiresAuth && !token) {
    next('/login');
  } else if (to.meta.guestOnly && token) {
    next('/dashboard');
  } else {
    next();
  }
});

export default router;