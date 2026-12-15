<template>
  <div class="w-full max-w-4xl mx-auto px-4 py-6 flex flex-col items-center min-h-[calc(100vh-80px)] justify-between pb-24 lg:pb-8 select-none">
    <!-- Top Study Session Header -->
    <header class="w-full flex items-center justify-between text-xs font-semibold text-on-surface-variant mb-4 gap-2">
      <div class="flex items-center gap-2 min-w-0">
        <router-link to="/library" class="p-1.5 rounded-xl hover:bg-surface-container transition-colors shrink-0" title="Quay lại Thư viện">
          <span class="material-symbols-outlined text-lg">arrow_back</span>
        </router-link>
        <span class="font-bold text-on-surface truncate max-w-[200px] sm:max-w-md">
          {{ studyStore.currentCard?.deck_name || 'Phiên học lặp lại ngắt quãng' }}
        </span>
        <span
          v-if="studyStore.currentMode === 'knowledge'"
          class="px-2.5 py-1 rounded-xl bg-primary-fixed text-on-primary-fixed text-[11px] font-bold flex items-center gap-1 shrink-0"
          title="Thẻ mới được chọn theo mối liên quan ngữ nghĩa trong Mạng tri thức"
        >
          <span class="material-symbols-outlined text-sm leading-none">hub</span>
          <span class="hidden sm:inline">Mạng tri thức</span>
        </span>
        <span
          v-else-if="studyStore.currentFilterMode === 'lapsed_only'"
          class="px-2.5 py-1 rounded-xl bg-amber-100 text-amber-800 text-[11px] font-bold shrink-0"
        >
          Ôn thẻ yếu
        </span>
        <span
          v-else
          class="px-2.5 py-1 rounded-xl bg-surface-container text-on-surface-variant text-[11px] font-bold shrink-0"
        >
          {{ activeSchedulerLabel }}
        </span>
        <router-link
          v-if="studyStore.currentCard?.deck_id"
          :to="`/decks/${studyStore.currentCard.deck_id}/stats`"
          class="flex items-center gap-1 px-2.5 py-1 rounded-xl bg-surface-container hover:bg-surface-container-high text-[11px] font-bold text-primary transition-colors shadow-sm shrink-0"
          title="Xem thống kê bộ thẻ"
        >
          <span class="material-symbols-outlined text-sm leading-none">insights</span>
          <span class="hidden sm:inline">Thống kê</span>
        </router-link>
      </div>

      <!-- Card Queue Counters -->
      <div class="flex items-center gap-2 font-mono shrink-0">
        <span class="px-2.5 py-1 rounded-xl bg-blue-100 text-blue-800 text-xs font-bold" title="Thẻ mới còn lại trong mục tiêu hôm nay">
          {{ studyStore.remainingCounts.new }} Mới
        </span>
        <span class="px-2.5 py-1 rounded-xl bg-amber-100 text-amber-800 text-xs font-bold" title="Thẻ đang học lại">
          {{ studyStore.remainingCounts.learning }} Đang học
        </span>
        <span class="px-2.5 py-1 rounded-xl bg-emerald-100 text-emerald-800 text-xs font-bold" title="Thẻ đến hạn ôn tập hôm nay">
          {{ studyStore.remainingCounts.due }} Cần ôn
        </span>
      </div>
    </header>

    <component :is="'style'" v-if="studyStore.currentCard && !cleanCard && scopedCardCss">{{ scopedCardCss }}</component>

    <!-- Loading State -->
    <div v-if="studyStore.isLoading" class="my-auto text-center py-24 text-outline">
      <span class="material-symbols-outlined animate-spin text-3xl text-primary mb-2">progress_activity</span>
      <p class="text-sm font-medium">Đang tải thẻ tiếp theo từ hàng đợi...</p>
    </div>

    <!-- Empty Queue State (Separated clearly by filterMode) -->
    <div
      v-else-if="!studyStore.currentCard"
      class="my-auto text-center py-12 max-w-lg bg-surface-container-lowest rounded-3xl p-8 sm:p-10 border border-outline-variant/30 shadow-xl flex flex-col items-center"
    >
      <div
        class="w-16 h-16 rounded-full flex items-center justify-center mb-4 shadow-sm"
        :class="studyStore.currentFilterMode === 'lapsed_only' ? 'bg-amber-100 text-amber-700' : 'bg-emerald-100 text-emerald-700'"
      >
        <span class="material-symbols-outlined text-3xl">
          {{ studyStore.currentFilterMode === 'lapsed_only' ? 'verified' : 'task_alt' }}
        </span>
      </div>

      <h2 class="text-2xl font-extrabold text-on-surface">
        {{
          studyStore.currentFilterMode === 'lapsed_only'
            ? 'Không còn thẻ yếu nào cần ôn!'
            : 'Hoàn thành mục tiêu hôm nay!'
        }}
      </h2>
      <p class="text-xs text-on-surface-variant mt-2 mb-6 max-w-sm leading-relaxed">
        <template v-if="studyStore.currentFilterMode === 'lapsed_only'">
          Tất cả thẻ từng quên hoặc đánh dấu khó trong phạm vi này đã được ôn xong hôm nay. Bạn có thể chuyển sang học theo lịch thông thường.
        </template>
        <template v-else-if="studyStore.rawNewAvailable > 0">
          Bạn đã hoàn thành toàn bộ thẻ đến hạn và hạn mức thẻ mới trong hôm nay. Vẫn còn {{ studyStore.rawNewAvailable.toLocaleString() }} thẻ mới nếu bạn muốn học thêm.
        </template>
        <template v-else>
          Bạn đã học hết toàn bộ thẻ đến hạn và không còn thẻ mới nào chưa học trong bộ thẻ này.
        </template>
      </p>

      <div class="flex flex-col sm:flex-row items-center justify-center gap-3 w-full">
        <button
          v-if="studyStore.currentFilterMode === 'lapsed_only'"
          @click="handleSwitchNormal"
          class="w-full sm:w-auto px-5 py-2.5 rounded-xl bg-secondary text-white font-bold text-xs shadow-[0_3px_0_0_#00452e] active:translate-y-[2px] active:shadow-none hover:bg-secondary/90 transition-all flex items-center justify-center gap-1.5"
        >
          <span class="material-symbols-outlined text-base">play_circle</span>
          <span>Học theo lịch thông thường</span>
        </button>

        <button
          v-else-if="studyStore.rawNewAvailable > 0"
          @click="handleIncreaseQuota"
          class="w-full sm:w-auto px-5 py-2.5 rounded-xl bg-secondary text-white font-bold text-xs shadow-[0_3px_0_0_#00452e] active:translate-y-[2px] active:shadow-none hover:bg-secondary/90 transition-all flex items-center justify-center gap-1.5"
        >
          <span class="material-symbols-outlined text-base">add_circle</span>
          <span>Học thêm (+10 thẻ mới)</span>
        </button>

        <router-link
          :to="studyStore.currentDeckId ? `/games?deck_id=${studyStore.currentDeckId}` : '/games'"
          class="w-full sm:w-auto px-5 py-2.5 rounded-xl bg-primary text-on-primary font-bold text-xs shadow-[0_3px_0_0_#1a0f91] active:translate-y-[2px] active:shadow-none hover:bg-primary-container transition-all flex items-center justify-center gap-1.5"
        >
          <span class="material-symbols-outlined text-base">sports_esports</span>
          <span>Luyện tập Quiz</span>
        </router-link>

        <router-link
          to="/dashboard"
          class="w-full sm:w-auto px-4 py-2.5 rounded-xl bg-surface-container-low font-bold text-xs text-on-surface hover:bg-surface-container transition-colors"
        >
          Tổng quan
        </router-link>
      </div>
    </div>

    <!-- Active 3D Flashcard Viewport -->
    <main v-else class="w-full flex flex-col items-center my-auto max-w-2xl relative">
      <!-- AI Knowledge Network Recommendation Strip -->
      <div
        v-if="studyStore.currentCard?.ai_reason"
        class="w-full mb-3 flex items-center justify-between gap-2 rounded-xl border border-indigo-200 bg-indigo-50/80 px-3.5 py-2 text-xs text-indigo-950"
      >
        <div class="flex items-center gap-2 min-w-0">
          <span class="material-symbols-outlined text-[17px] text-primary shrink-0" aria-hidden="true">hub</span>
          <span class="truncate">
            AI nối tiếp từ: <strong>{{ studyStore.currentCard.ai_reason.related_label }}</strong>
          </span>
        </div>
        <span class="shrink-0 rounded-full bg-white px-2 py-0.5 text-[11px] font-bold text-primary border border-indigo-100">
          Tương đồng {{ Math.round(studyStore.currentCard.ai_reason.similarity * 100) }}%
        </span>
      </div>
      <!-- Floating Swipe Action Badges -->
      <transition name="fade">
        <div
          v-if="activeSwipeDirection === 'good'"
          class="absolute top-6 right-6 z-30 px-4 py-2 rounded-xl bg-blue-600 text-white font-extrabold text-sm shadow-xl flex items-center gap-1.5 pointer-events-none"
        >
          <span>Tốt</span>
          <span class="material-symbols-outlined text-base">arrow_forward</span>
        </div>
      </transition>

      <transition name="fade">
        <div
          v-if="activeSwipeDirection === 'again'"
          class="absolute top-6 left-6 z-30 px-4 py-2 rounded-xl bg-red-600 text-white font-extrabold text-sm shadow-xl flex items-center gap-1.5 pointer-events-none"
        >
          <span class="material-symbols-outlined text-base">arrow_back</span>
          <span>Quên</span>
        </div>
      </transition>

      <transition name="fade">
        <div
          v-if="activeSwipeDirection === 'easy'"
          class="absolute top-6 left-1/2 -translate-x-1/2 z-30 px-4 py-2 rounded-xl bg-emerald-600 text-white font-extrabold text-sm shadow-xl flex items-center gap-1.5 pointer-events-none"
        >
          <span class="material-symbols-outlined text-base">arrow_upward</span>
          <span>Dễ</span>
        </div>
      </transition>

      <transition name="fade">
        <div
          v-if="activeSwipeDirection === 'hard'"
          class="absolute bottom-6 left-1/2 -translate-x-1/2 z-30 px-4 py-2 rounded-xl bg-amber-600 text-white font-extrabold text-sm shadow-xl flex items-center gap-1.5 pointer-events-none"
        >
          <span class="material-symbols-outlined text-base">arrow_downward</span>
          <span>Khó</span>
        </div>
      </transition>

      <!-- 3D Perspective Card Stage (touch-action: none + pointer capture prevents cursor sticking) -->
      <div
        class="w-full perspective-1000 relative select-none touch-none"
        @pointerdown="handlePointerDown"
        @pointermove="handlePointerMove"
        @pointerup="handlePointerUp"
        @pointercancel="handlePointerCancel"
        @lostpointercapture="handlePointerCancel"
      >
        <div
          class="w-full min-h-[420px] rounded-3xl cursor-grab active:cursor-grabbing relative preserve-3d will-change-transform"
          :class="{
            'pointer-events-none': isFlinging,
          }"
          :style="cardTransformStyle"
        >
          <!-- ================= FRONT FACE ================= -->
          <div
            class="flashcard-face flashcard-front w-full h-full min-h-[420px] rounded-3xl p-6 sm:p-8 flex flex-col justify-between shadow-[0_8px_30px_rgb(0,0,0,0.08)] border bg-surface-container-lowest text-on-surface border-outline-variant/30"
          >
            <div class="flex items-center justify-between pb-4 border-b border-surface-container-high/40">
              <span class="px-2.5 py-0.5 rounded-full text-xs font-bold uppercase tracking-wider bg-primary-fixed text-on-primary-fixed">
                {{ cleanCard?.level_tag || 'Thẻ ghi nhớ' }}
              </span>

              <div class="flex items-center gap-2">
                <button
                  v-if="hasHint"
                  @click.stop="showHint = !showHint"
                  class="flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-surface-container-low text-on-surface-variant hover:bg-surface-container transition-all"
                  title="Xem gợi ý (H)"
                >
                  <span class="material-symbols-outlined text-base">lightbulb</span>
                  <span>{{ showHint ? 'Ẩn gợi ý' : 'Gợi ý' }}</span>
                  <kbd class="text-[10px] opacity-70 px-1 rounded bg-black/10">H</kbd>
                </button>

                <button
                  @click.stop="toggleFlip"
                  class="flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-surface-container-low text-on-surface-variant hover:bg-surface-container transition-all"
                  title="Lật sang mặt sau (Space)"
                >
                  <span class="material-symbols-outlined text-base">sync</span>
                  <span class="hidden sm:inline">Lật thẻ</span>
                  <kbd class="text-[10px] opacity-70 px-1 rounded bg-black/10">Space</kbd>
                </button>
              </div>
            </div>

            <transition name="fade">
              <div
                v-if="showHint"
                class="p-3 my-2 rounded-xl text-center text-xs font-semibold bg-primary-fixed/20 text-primary border border-primary/20"
              >
                <span>{{ hintContent }}</span>
              </div>
            </transition>

            <div class="my-auto py-6 flex flex-col items-center justify-center text-center w-full">
              <!-- MCQ Card Presentation (GPLX A1 / B2 / Multiple Choice) -->
              <template v-if="cleanCard && cleanCard.card_format === 'mcq'">
                <h2 class="text-lg sm:text-xl font-extrabold text-on-surface leading-snug mb-4 max-w-xl">
                  {{ cleanCard.term }}
                </h2>
                <img
                  v-if="cleanCard.image_url"
                  :src="cleanCard.image_url"
                  alt="Hình minh họa"
                  class="max-h-44 rounded-xl mb-4 mx-auto object-contain border border-outline-variant/20 shadow-sm"
                />
                <div class="w-full max-w-xl flex flex-col gap-2 text-left">
                  <button
                    v-for="opt in cleanCard.mcq_options"
                    :key="opt.key"
                    type="button"
                    @click.stop="selectedMcqChoice = opt.key; toggleFlip()"
                    class="w-full p-3 rounded-xl border border-outline-variant/30 bg-surface-container-low/60 hover:border-primary/50 hover:bg-primary-fixed/15 transition-colors flex items-start gap-2.5 text-xs sm:text-sm"
                  >
                    <span class="w-6 h-6 rounded-xl bg-surface-container-high font-bold flex items-center justify-center shrink-0 text-xs">
                      {{ opt.key }}
                    </span>
                    <span class="font-medium text-on-surface leading-snug">{{ opt.label }}</span>
                  </button>
                </div>
              </template>

              <!-- Standard Card Presentation -->
              <template v-else-if="cleanCard">
                <p v-if="cleanCard.phonetic" class="text-sm sm:text-base font-semibold text-primary mb-2 tracking-wide">
                  {{ cleanCard.phonetic }}
                </p>
                <h1 class="text-3xl sm:text-5xl font-black text-on-surface tracking-tight my-2 break-words max-w-full">
                  {{ cleanCard.term }}
                </h1>
                <p class="text-xs text-outline mt-3">
                  <span class="sr-only">Nhấp vào thẻ hoặc bấm phím Space để xem đáp án</span>
                </p>
              </template>

              <!-- Raw Template Fallback (Cloze / Type-in) -->
              <div v-else class="anki-render w-full" v-html="safeFrontHtml" @click="handleAnkiHtmlClick"></div>
            </div>

            <div class="pt-3 border-t text-center text-[11px] text-outline border-surface-container-high/40">
              Kéo thẻ sang Trái (Quên) • Phải (Tốt) • Lên (Dễ) • Xuống (Khó)
            </div>
          </div>

          <!-- ================= BACK FACE ================= -->
          <div
            class="flashcard-face flashcard-back w-full h-full min-h-[420px] rounded-3xl p-6 sm:p-8 flex flex-col justify-between shadow-[0_8px_30px_rgb(0,0,0,0.08)] border bg-surface-container-lowest text-on-surface border-outline-variant/30"
          >
            <div class="flex items-center justify-between pb-4 border-b border-surface-container-high/40">
              <span class="px-2.5 py-0.5 rounded-full text-xs font-bold uppercase tracking-wider bg-emerald-100 text-emerald-800">
                Đáp án & Giải nghĩa
              </span>

              <button
                @click.stop="toggleFlip"
                class="flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-surface-container-low text-on-surface-variant hover:bg-surface-container transition-all"
                title="Lật lại mặt trước (Space)"
              >
                <span class="material-symbols-outlined text-base">undo</span>
                <span class="hidden sm:inline">Mặt trước</span>
                <kbd class="text-[10px] opacity-70 px-1 rounded bg-black/10">Space</kbd>
              </button>
            </div>

            <div class="my-auto py-4 flex flex-col items-center justify-center text-center w-full">
              <!-- MCQ Back Presentation -->
              <template v-if="cleanCard && cleanCard.card_format === 'mcq'">
                <h2 class="text-base sm:text-lg font-bold text-on-surface leading-snug mb-3 max-w-xl">
                  {{ cleanCard.term }}
                </h2>
                <div class="w-full max-w-xl flex flex-col gap-2 text-left mb-3">
                  <div
                    v-for="opt in cleanCard.mcq_options"
                    :key="opt.key"
                    class="w-full p-2.5 rounded-xl border-2 flex items-start gap-2.5 text-xs sm:text-sm"
                    :class="
                      opt.key === cleanCard.mcq_correct_key
                        ? 'bg-emerald-50 border-secondary text-on-surface'
                        : (selectedMcqChoice === opt.key ? 'bg-red-50 border-error text-on-surface' : 'bg-surface-container-low/50 border-transparent opacity-70')
                    "
                  >
                    <span
                      class="w-6 h-6 rounded-xl font-bold flex items-center justify-center shrink-0 text-xs"
                      :class="opt.key === cleanCard.mcq_correct_key ? 'bg-secondary text-white' : 'bg-surface-container-high'"
                    >
                      {{ opt.key }}
                    </span>
                    <span class="font-semibold leading-snug">{{ opt.label }}</span>
                  </div>
                </div>
                <div v-if="cleanCard.mcq_explanation" class="w-full max-w-xl text-left p-3 rounded-xl bg-surface-container-low border border-outline-variant/20 text-xs text-on-surface-variant whitespace-pre-line">
                  <strong class="text-primary">Giải thích:</strong> {{ cleanCard.mcq_explanation }}
                </div>
              </template>

              <!-- Standard Back Presentation -->
              <template v-else-if="cleanCard">
                <div class="flex items-center gap-2.5 flex-wrap justify-center mb-1">
                  <h2 class="text-2xl sm:text-3xl font-extrabold text-on-surface">
                    {{ cleanCard.term }}
                  </h2>
                  <span v-if="cleanCard.phonetic" class="text-sm font-semibold text-outline">
                    ({{ cleanCard.phonetic }})
                  </span>
                </div>

                <img
                  v-if="cleanCard.image_url"
                  :src="cleanCard.image_url"
                  alt="Hình minh họa"
                  class="max-h-40 rounded-xl my-2 mx-auto object-contain border border-outline-variant/20 shadow-sm"
                />

                <div class="mt-2 mb-3 px-4 py-2 rounded-xl bg-surface-container-low border border-outline-variant/20 max-w-lg w-full">
                  <p class="text-base sm:text-lg font-bold text-primary leading-relaxed whitespace-pre-line">
                    {{ cleanCard.meaning }}
                  </p>
                </div>

                <div v-if="cleanCard.examples && cleanCard.examples.length > 0" class="w-full text-left max-w-lg">
                  <div class="flex items-center gap-1.5 text-xs font-bold text-on-surface-variant mb-2">
                    <span class="material-symbols-outlined text-base text-primary">menu_book</span>
                    <span>Ví dụ & Ngữ cảnh</span>
                  </div>
                  <div class="flex flex-col gap-2 max-h-48 overflow-y-auto pr-1">
                    <div
                      v-for="(ex, idx) in cleanCard.examples"
                      :key="idx"
                      class="p-2.5 rounded-xl bg-surface-container-lowest border border-outline-variant/15 text-xs text-on-surface leading-relaxed font-medium whitespace-pre-line"
                    >
                      {{ ex }}
                    </div>
                  </div>
                </div>
              </template>

              <!-- Raw Template Fallback -->
              <div v-else class="anki-render w-full" v-html="safeBackHtml" @click="handleAnkiHtmlClick"></div>
            </div>

            <div class="pt-3 border-t text-center text-[11px] text-outline border-surface-container-high/40">
              <span class="sr-only">Chọn mức độ ghi nhớ bên dưới hoặc vuốt thẻ để xếp lịch ôn tập</span>
            </div>
          </div>
        </div>
      </div>
    </main>

    <!-- FIXED BOTTOM ACTION DOCK -->
    <footer v-if="studyStore.currentCard" class="w-full max-w-2xl mt-4 z-20">
      <div v-if="!isFlipped" class="w-full">
        <button
          @click="toggleFlip"
          class="w-full py-4 rounded-xl bg-primary text-on-primary font-bold text-sm sm:text-base shadow-[0_4px_0_0_#1a0f91] active:translate-y-[2px] active:shadow-none hover:bg-primary-container transition-all flex items-center justify-center gap-2"
        >
          <span class="material-symbols-outlined text-xl">flip</span>
          <span>Xem đáp án / Lật thẻ</span>
          <kbd class="text-xs px-2.5 py-1 rounded font-mono bg-white/20">Space</kbd>
        </button>
      </div>

      <div v-else class="flex flex-col gap-2 w-full">
        <div class="grid grid-cols-4 gap-2 sm:gap-3">
          <button
            :disabled="isSubmitting" @click="submitRating(1)"
            class="flex flex-col items-center justify-between p-2.5 sm:p-3 rounded-xl bg-red-50 hover:bg-red-100/90 text-red-700 border-2 border-red-500 shadow-[0_3px_0_0_#dc2626] active:translate-y-[2px] active:shadow-none transition-all"
          >
            <div class="flex items-center justify-between w-full text-xs font-bold">
              <span>Quên</span>
              <kbd class="bg-red-200/80 text-red-800 px-1 rounded text-[10px]">1</kbd>
            </div>
            <span class="text-base sm:text-lg font-extrabold my-1">{{ studyStore.currentCard.next_intervals.again }}</span>
            <span class="text-[10px] opacity-75">Học lại</span>
          </button>

          <button
            :disabled="isSubmitting" @click="submitRating(2)"
            class="flex flex-col items-center justify-between p-2.5 sm:p-3 rounded-xl bg-amber-50 hover:bg-amber-100/90 text-amber-800 border-2 border-amber-500 shadow-[0_3px_0_0_#d97706] active:translate-y-[2px] active:shadow-none transition-all"
          >
            <div class="flex items-center justify-between w-full text-xs font-bold">
              <span>Khó</span>
              <kbd class="bg-amber-200/80 text-amber-900 px-1 rounded text-[10px]">2</kbd>
            </div>
            <span class="text-base sm:text-lg font-extrabold my-1">{{ studyStore.currentCard.next_intervals.hard }}</span>
            <span class="text-[10px] opacity-75">Thử thách</span>
          </button>

          <button
            :disabled="isSubmitting" @click="submitRating(3)"
            class="flex flex-col items-center justify-between p-2.5 sm:p-3 rounded-xl bg-blue-50 hover:bg-blue-100/90 text-blue-700 border-2 border-blue-600 shadow-[0_3px_0_0_#2563eb] active:translate-y-[2px] active:shadow-none transition-all"
          >
            <div class="flex items-center justify-between w-full text-xs font-bold">
              <span>Tốt</span>
              <kbd class="bg-blue-200/80 text-blue-900 px-1 rounded text-[10px]">3</kbd>
            </div>
            <span class="text-base sm:text-lg font-extrabold my-1">{{ studyStore.currentCard.next_intervals.good }}</span>
            <span class="text-[10px] opacity-75">Mục tiêu</span>
          </button>

          <button
            :disabled="isSubmitting" @click="submitRating(4)"
            class="flex flex-col items-center justify-between p-2.5 sm:p-3 rounded-xl bg-emerald-50 hover:bg-emerald-100/90 text-emerald-800 border-2 border-emerald-500 shadow-[0_3px_0_0_#059669] active:translate-y-[2px] active:shadow-none transition-all"
          >
            <div class="flex items-center justify-between w-full text-xs font-bold">
              <span>Dễ</span>
              <kbd class="bg-emerald-200/80 text-emerald-900 px-1 rounded text-[10px]">4</kbd>
            </div>
            <span class="text-base sm:text-lg font-extrabold my-1">{{ studyStore.currentCard.next_intervals.easy }}</span>
            <span class="text-[10px] opacity-75">Nhớ sâu</span>
          </button>
        </div>

        <button
          @click="toggleFlip"
          class="text-center text-xs text-outline hover:text-on-surface py-1 transition-colors flex items-center justify-center gap-1"
        >
          <span class="material-symbols-outlined text-sm">undo</span>
          <span>Lật lại mặt trước</span>
        </button>
        <p v-if="submitError" class="text-center text-xs font-semibold text-red-600">{{ submitError }}</p>
      </div>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue';
import { useRoute } from 'vue-router';
import { useStudyStore } from '../stores/study';
import { useAuthStore } from '../stores/auth';
import { scopeCss } from '../utils/scopeCss';
import { sanitizeCardHtml, handleAnkiHtmlClick } from '../utils/ankiHtml';

const route = useRoute();
const studyStore = useStudyStore();
const authStore = useAuthStore();

const isFlipped = ref(false);
const showHint = ref(false);
const selectedMcqChoice = ref<string | null>(null);
let startTime = Date.now();

// Inertial pointer swipe physics
const isDragging = ref(false);
const activePointerId = ref<number | null>(null);
const dragStartX = ref(0);
const dragStartY = ref(0);
const dragDeltaX = ref(0);
const dragDeltaY = ref(0);
const isFlinging = ref(false);
const flingX = ref(0);
const flingY = ref(0);
let pointerSamples: Array<{ x: number; y: number; t: number }> = [];

const cleanCard = computed(() => studyStore.currentCard?.clean_data || null);
const scopedCardCss = computed(() => scopeCss(studyStore.currentCard?.rendered.css || ''));
const safeFrontHtml = computed(() => sanitizeCardHtml(studyStore.currentCard?.rendered.front_html));
const safeBackHtml = computed(() => sanitizeCardHtml(studyStore.currentCard?.rendered.back_html));
const activeSchedulerLabel = computed(() =>
  authStore.user?.preferred_scheduler === 'sm2' ? 'Anki SM-2' : 'FSRS-5'
);

const isSubmitting = ref(false);
const submitError = ref('');

const hasHint = computed(() => {
  if (cleanCard.value) {
    return cleanCard.value.examples.length > 0 || !!cleanCard.value.notes;
  }
  const fields = studyStore.currentCard?.fields || {};
  return !!(fields['Reading'] || fields['Furigana'] || fields['Hint'] || fields['Example'] || fields['Examples']);
});

const hintContent = computed(() => {
  if (cleanCard.value) {
    if (cleanCard.value.examples.length > 0) return cleanCard.value.examples[0];
    return cleanCard.value.notes || '';
  }
  const fields = studyStore.currentCard?.fields || {};
  return fields['Example'] || fields['Examples'] || fields['Reading'] || fields['Furigana'] || fields['Hint'] || '';
});

const cardTransformStyle = computed(() => {
  const flipDeg = isFlipped.value ? 'rotateY(180deg)' : 'rotateY(0deg)';
  if (isFlinging.value) {
    return {
      transform: `translate3d(${flingX.value}px, ${flingY.value}px, 0) rotate(${flingX.value * 0.05}deg) ${flipDeg}`,
      opacity: '0',
      transition: 'transform 0.32s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.28s ease-out',
    };
  }
  if (isDragging.value) {
    const tilt = Math.max(-14, Math.min(14, dragDeltaX.value * 0.06));
    return {
      transform: `translate3d(${dragDeltaX.value}px, ${dragDeltaY.value}px, 0) rotate(${tilt}deg) ${flipDeg}`,
      transition: 'none',
    };
  }
  return {
    transform: `translate3d(0px, 0px, 0) rotate(0deg) ${flipDeg}`,
    transition: 'transform 0.42s cubic-bezier(0.22, 1, 0.36, 1)',
  };
});

const activeSwipeDirection = computed(() => {
  if (!isDragging.value) return null;
  const dx = dragDeltaX.value;
  const dy = dragDeltaY.value;
  const absX = Math.abs(dx);
  const absY = Math.abs(dy);
  if (absX < 36 && absY < 36) return null;
  if (absX > absY) return dx > 0 ? 'good' : 'again';
  return dy < 0 ? 'easy' : 'hard';
});

onMounted(async () => {
  const deckId = route.query.deck_id ? Number(route.query.deck_id) : null;
  const filterMode = route.query.filter_mode ? String(route.query.filter_mode) : 'all';
  const mode = route.query.mode ? String(route.query.mode) : 'srs';
  await studyStore.fetchNextCard(deckId, filterMode, mode);
  startTime = Date.now();
  window.addEventListener('keydown', handleKeydown);
  window.addEventListener('blur', handleWindowBlur);
});

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown);
  window.removeEventListener('blur', handleWindowBlur);
});

function toggleFlip() {
  isFlipped.value = !isFlipped.value;
  if (isFlipped.value) {
    studyStore.revealAnswer();
  }
}

function resetCardPosition() {
  isDragging.value = false;
  activePointerId.value = null;
  dragDeltaX.value = 0;
  dragDeltaY.value = 0;
  flingX.value = 0;
  flingY.value = 0;
  isFlinging.value = false;
  pointerSamples = [];
}

function handleWindowBlur() {
  if (isDragging.value) {
    resetCardPosition();
  }
}

async function handleIncreaseQuota() {
  await studyStore.increaseDailyQuota(10);
  startTime = Date.now();
}

async function handleSwitchNormal() {
  await studyStore.switchToNormalStudy();
  startTime = Date.now();
}

async function submitRating(rating: number) {
  if (isSubmitting.value || !isFlipped.value || !studyStore.currentCard) {
    resetCardPosition();
    return;
  }
  isSubmitting.value = true;
  submitError.value = '';
  const timeTaken = Date.now() - startTime;
  try {
    await studyStore.answerCard(rating, timeTaken);
    isFlipped.value = false;
    showHint.value = false;
    selectedMcqChoice.value = null;
    startTime = Date.now();
  } catch (err) {
    console.error(err);
    submitError.value = 'Không gửi được đánh giá, vui lòng thử lại.';
  } finally {
    resetCardPosition();
    isSubmitting.value = false;
  }
}

function handlePointerDown(e: PointerEvent) {
  if (e.button !== 0 || isFlinging.value) return;
  if ((e.target as HTMLElement).closest('button, a, kbd, input, textarea')) return;

  const target = e.currentTarget as HTMLElement | null;
  if (target && target.setPointerCapture) {
    try {
      target.setPointerCapture(e.pointerId);
    } catch {
      // ignore if capture unavailable
    }
  }
  activePointerId.value = e.pointerId;
  isDragging.value = true;
  dragStartX.value = e.clientX;
  dragStartY.value = e.clientY;
  dragDeltaX.value = 0;
  dragDeltaY.value = 0;
  pointerSamples = [{ x: e.clientX, y: e.clientY, t: performance.now() }];
}

function handlePointerMove(e: PointerEvent) {
  if (!isDragging.value || activePointerId.value !== e.pointerId) return;
  dragDeltaX.value = e.clientX - dragStartX.value;
  dragDeltaY.value = e.clientY - dragStartY.value;

  const now = performance.now();
  pointerSamples.push({ x: e.clientX, y: e.clientY, t: now });
  if (pointerSamples.length > 6) pointerSamples.shift();
}

function computeVelocity(): { vx: number; vy: number } {
  if (pointerSamples.length < 2) return { vx: 0, vy: 0 };
  const first = pointerSamples[0];
  const last = pointerSamples[pointerSamples.length - 1];
  const dt = Math.max(8, last.t - first.t);
  return {
    vx: (last.x - first.x) / dt,
    vy: (last.y - first.y) / dt,
  };
}

function releaseCapture(e: PointerEvent) {
  const target = e.currentTarget as HTMLElement | null;
  if (target && target.releasePointerCapture && activePointerId.value !== null) {
    try {
      if (target.hasPointerCapture(activePointerId.value)) {
        target.releasePointerCapture(activePointerId.value);
      }
    } catch {
      // ignore
    }
  }
}

function handlePointerCancel(e: PointerEvent) {
  releaseCapture(e);
  resetCardPosition();
}

async function handlePointerUp(e: PointerEvent) {
  if (!isDragging.value || activePointerId.value !== e.pointerId) return;
  releaseCapture(e);
  isDragging.value = false;
  activePointerId.value = null;

  const dx = dragDeltaX.value;
  const dy = dragDeltaY.value;
  const dist = Math.hypot(dx, dy);
  const { vx, vy } = computeVelocity();
  const speed = Math.hypot(vx, vy);

  if (dist < 10 && speed < 0.25) {
    resetCardPosition();
    toggleFlip();
    return;
  }

  const triggered = dist > 85 || (dist > 36 && speed > 0.52);

  if (triggered && (!isFlipped.value || isSubmitting.value)) {
    resetCardPosition();
    if (!isFlipped.value) toggleFlip();
    return;
  }

  if (triggered) {
    const absX = Math.abs(dx);
    const absY = Math.abs(dy);
    const direction = absX > absY ? (dx > 0 ? 'good' : 'again') : (dy < 0 ? 'easy' : 'hard');

    isFlinging.value = true;
    const inertiaX = vx * 240;
    const inertiaY = vy * 240;

    if (direction === 'good') {
      flingX.value = Math.max(window.innerWidth * 0.75, dx + inertiaX);
      flingY.value = dy * 1.4 + inertiaY;
      setTimeout(() => submitRating(3), 180);
    } else if (direction === 'again') {
      flingX.value = Math.min(-window.innerWidth * 0.75, dx + inertiaX);
      flingY.value = dy * 1.4 + inertiaY;
      setTimeout(() => submitRating(1), 180);
    } else if (direction === 'easy') {
      flingX.value = dx * 1.4 + inertiaX;
      flingY.value = Math.min(-window.innerHeight * 0.75, dy + inertiaY);
      setTimeout(() => submitRating(4), 180);
    } else {
      flingX.value = dx * 1.4 + inertiaX;
      flingY.value = Math.max(window.innerHeight * 0.75, dy + inertiaY);
      setTimeout(() => submitRating(2), 180);
    }
  } else {
    dragDeltaX.value = 0;
    dragDeltaY.value = 0;
  }
}

function handleKeydown(e: KeyboardEvent) {
  if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;

  if (e.code === 'Space') {
    e.preventDefault();
    if (!e.repeat) toggleFlip();
  } else if (e.key === 'h' || e.key === 'H') {
    e.preventDefault();
    showHint.value = !showHint.value;
  } else if (isFlipped.value && !e.repeat) {
    if (e.key === '1') {
      e.preventDefault();
      submitRating(1);
    } else if (e.key === '2') {
      e.preventDefault();
      submitRating(2);
    } else if (e.key === '3') {
      e.preventDefault();
      submitRating(3);
    } else if (e.key === '4') {
      e.preventDefault();
      submitRating(4);
    }
  }
}
</script>

<style scoped>
.perspective-1000 {
  perspective: 1200px;
}
.preserve-3d {
  transform-style: preserve-3d;
}
.anki-render {
  text-align: center;
  font-size: 1.2rem;
  line-height: 1.6;
}
.anki-render :deep(.cloze) {
  font-weight: 800;
  color: #2563eb;
}
.anki-render :deep(.anki-typeans) {
  margin-top: 0.75rem;
  width: 100%;
  max-width: 24rem;
  padding: 0.5rem 0.75rem;
  border-radius: 0.75rem;
  border: 1px solid rgb(0 0 0 / 0.2);
  font-size: 1rem;
}
.anki-render :deep(.anki-typeans-answer code) {
  font-family: inherit;
  font-weight: 700;
  color: #059669;
}
.anki-render :deep(img) {
  max-width: 100%;
  margin: 0 auto;
}
.flashcard-face {
  backface-visibility: hidden;
  -webkit-backface-visibility: hidden;
}
.flashcard-front {
  transform: rotateY(0deg);
}
.flashcard-back {
  transform: rotateY(180deg);
  position: absolute;
  top: 0;
  left: 0;
}
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
