<template>
  <div class="w-full max-w-7xl mx-auto px-4 sm:px-8 py-8 flex flex-col gap-6 pb-24 lg:pb-8">
    <!-- Top Breadcrumb & Actions -->
    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div class="flex items-center gap-3">
        <router-link to="/library" class="p-2 rounded-xl bg-surface-container-low hover:bg-surface-container text-on-surface-variant transition-colors">
          <span class="material-symbols-outlined text-lg leading-none">arrow_back</span>
        </router-link>
        <div>
          <h1 class="text-2xl font-extrabold text-on-surface tracking-tight flex items-center gap-2">
            <span>{{ statsData?.deck?.name || 'Thống kê bộ thẻ' }}</span>
          </h1>
          <p class="text-xs text-on-surface-variant mt-0.5">
            {{ statsData?.deck?.description || 'Phân tích tiến độ học, tỷ lệ ghi nhớ và phân bố trạng thái thẻ' }}
          </p>
        </div>
      </div>

      <div class="flex items-center gap-2 p-1 bg-surface-container-low rounded-2xl border border-outline-variant/20 self-start sm:self-auto">
        <router-link
          :to="`/study?deck_id=${deckId}`"
          class="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-on-surface-variant hover:text-on-surface transition-colors"
        >
          <span class="material-symbols-outlined text-base">style</span>
          <span>Học bộ thẻ</span>
        </router-link>

        <router-link
          :to="`/browse?deck_id=${deckId}`"
          class="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-on-surface-variant hover:text-on-surface transition-colors"
        >
          <span class="material-symbols-outlined text-base">format_list_bulleted</span>
          <span>Danh sách thẻ</span>
        </router-link>

        <div class="flex items-center gap-1.5 px-4 py-1.5 rounded-xl text-xs font-bold bg-primary text-on-primary shadow-sm">
          <span class="material-symbols-outlined text-base">pie_chart</span>
          <span>Thống kê</span>
        </div>
      </div>
    </div>

    <!-- Quick Action Pills -->
    <div class="flex items-center gap-2">
      <button
        @click="showGuideModal = true"
        class="flex items-center gap-1 px-3 py-1.5 rounded-xl bg-surface-container-lowest border border-outline-variant/30 text-xs font-semibold text-on-surface hover:bg-surface-container transition-colors shadow-sm"
      >
        <span class="material-symbols-outlined text-base text-primary">help</span>
        <span>Hướng dẫn đọc biểu đồ</span>
      </button>

      <button
        @click="fetchStats"
        class="flex items-center gap-1 px-3 py-1.5 rounded-xl bg-surface-container-lowest border border-outline-variant/30 text-xs font-semibold text-on-surface hover:bg-surface-container transition-colors shadow-sm"
      >
        <span class="material-symbols-outlined text-base text-outline" :class="{ 'animate-spin': isLoading }">sync</span>
        <span>Làm mới</span>
      </button>

      <router-link
        :to="`/games?deck_id=${deckId}`"
        class="flex items-center gap-1 px-3 py-1.5 rounded-xl bg-surface-container-lowest border border-outline-variant/30 text-xs font-semibold text-on-surface hover:bg-surface-container transition-colors shadow-sm ml-auto"
      >
        <span class="material-symbols-outlined text-base text-secondary">sports_esports</span>
        <span>Chơi Quiz</span>
      </router-link>
    </div>

    <div v-if="isLoading" class="p-20 text-center text-outline">
      <span class="material-symbols-outlined animate-spin text-3xl text-primary mb-2">progress_activity</span>
      <p class="text-xs font-semibold">Đang tổng hợp dữ liệu thống kê bộ thẻ...</p>
    </div>

    <div v-else-if="errorMessage" class="p-12 text-center bg-surface-container-lowest rounded-2xl border border-red-200">
      <span class="material-symbols-outlined text-3xl text-red-500 mb-2">error</span>
      <p class="text-sm font-bold text-red-600">{{ errorMessage }}</p>
    </div>

    <div v-else-if="statsData" class="flex flex-col gap-6">
      <!-- 1. TỔNG QUAN (4 KPI Cards) -->
      <section class="bg-surface-container-lowest rounded-2xl p-6 border border-outline-variant/20 shadow-sm flex flex-col gap-4">
        <div class="flex items-center justify-between pb-3 border-b border-surface-container-high/40">
          <div class="flex items-center gap-2 text-on-surface font-extrabold text-base">
            <span class="material-symbols-outlined text-primary">analytics</span>
            <span>Tổng quan bộ thẻ</span>
          </div>
          <span class="text-xs text-outline font-semibold">{{ statsData.deck.name }}</span>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div class="flex items-center gap-4 p-4 rounded-2xl bg-surface-container-low/40 border border-outline-variant/20">
            <div class="w-12 h-12 rounded-2xl bg-emerald-100 text-emerald-800 flex items-center justify-center shrink-0">
              <span class="material-symbols-outlined text-2xl">layers</span>
            </div>
            <div>
              <div class="text-2xl font-black text-on-surface">{{ statsData.overview.total_cards.toLocaleString() }}</div>
              <div class="text-xs font-bold text-outline">Tổng số thẻ</div>
              <div class="text-[11px] text-on-surface-variant mt-0.5">Bao gồm toàn bộ bộ thẻ con</div>
            </div>
          </div>

          <div class="flex items-center gap-4 p-4 rounded-2xl bg-surface-container-low/40 border border-outline-variant/20">
            <div class="w-12 h-12 rounded-2xl bg-orange-100 text-orange-800 flex items-center justify-center shrink-0">
              <span class="material-symbols-outlined text-2xl">trending_up</span>
            </div>
            <div>
              <div class="text-2xl font-black text-on-surface">{{ statsData.overview.progress_percent }}%</div>
              <div class="text-xs font-bold text-outline">Tiến độ đã học</div>
              <div class="text-[11px] text-on-surface-variant mt-0.5">
                {{ statsData.overview.studied_cards.toLocaleString() }} / {{ statsData.overview.total_cards.toLocaleString() }} thẻ đã học
              </div>
            </div>
          </div>

          <div class="flex items-center gap-4 p-4 rounded-2xl bg-surface-container-low/40 border border-outline-variant/20">
            <div class="w-12 h-12 rounded-2xl bg-blue-100 text-blue-800 flex items-center justify-center shrink-0">
              <span class="material-symbols-outlined text-2xl">track_changes</span>
            </div>
            <div>
              <div class="text-2xl font-black text-on-surface">{{ statsData.overview.retention_rate }}%</div>
              <div class="text-xs font-bold text-outline">Tỷ lệ ghi nhớ</div>
              <div class="text-[11px] text-on-surface-variant mt-0.5">
                {{ statsData.overview.success_reviews }} đúng · {{ statsData.overview.fail_reviews }} quên
              </div>
            </div>
          </div>

          <div class="flex items-center gap-4 p-4 rounded-2xl bg-surface-container-low/40 border border-outline-variant/20">
            <div class="w-12 h-12 rounded-2xl bg-amber-100 text-amber-800 flex items-center justify-center shrink-0">
              <span class="material-symbols-outlined text-2xl">auto_awesome</span>
            </div>
            <div>
              <div class="text-2xl font-black text-on-surface">{{ statsData.overview.total_reviews.toLocaleString() }}</div>
              <div class="text-xs font-bold text-outline">Tổng lượt ôn tập</div>
              <div class="text-[11px] text-on-surface-variant mt-0.5">
                Trung bình {{ statsData.overview.avg_reviews_per_card }} lượt / thẻ
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- 2. PHÂN BỐ TRẠNG THÁI (Fixed Donut) & LỊCH SỬ 14 NGÀY -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <!-- Donut Chart -->
        <section class="bg-surface-container-lowest rounded-2xl p-6 border border-outline-variant/20 shadow-sm flex flex-col gap-4">
          <div class="flex items-center justify-between pb-3 border-b border-surface-container-high/40">
            <div class="flex items-center gap-2 text-on-surface font-extrabold text-base">
              <span class="material-symbols-outlined text-amber-600">donut_large</span>
              <span>Phân bố trạng thái thẻ</span>
            </div>
            <span class="text-[11px] text-outline">Tổng = 100% số thẻ</span>
          </div>

          <div class="flex flex-col sm:flex-row items-center justify-around gap-6 py-2">
            <div class="relative w-48 h-48 flex items-center justify-center shrink-0">
              <svg viewBox="0 0 100 100" class="w-full h-full -rotate-90 transform">
                <circle cx="50" cy="50" r="38" fill="transparent" stroke="#e2e8f0" stroke-width="12" />
                <circle
                  v-for="slice in donutSlices"
                  :key="slice.label"
                  cx="50"
                  cy="50"
                  r="38"
                  fill="transparent"
                  :stroke="slice.color"
                  stroke-width="12"
                  :stroke-dasharray="`${slice.dashLength} ${CIRCUMFERENCE - slice.dashLength}`"
                  :stroke-dashoffset="slice.offset"
                  class="transition-all duration-700"
                />
              </svg>

              <div class="absolute inset-0 flex flex-col items-center justify-center text-center">
                <span class="text-2xl font-black text-on-surface tracking-tight">
                  {{ statsData.overview.total_cards.toLocaleString() }}
                </span>
                <span class="text-[10px] font-extrabold text-outline uppercase tracking-wider">Tổng thẻ</span>
              </div>
            </div>

            <div class="flex flex-col gap-2 w-full text-xs">
              <div
                v-for="row in statusLegendRows"
                :key="row.label"
                class="flex items-center justify-between px-3 py-2 rounded-xl bg-surface-container-low/40"
              >
                <div class="flex items-center gap-2">
                  <span class="w-3 h-3 rounded-full shrink-0" :style="{ backgroundColor: row.color }"></span>
                  <span class="font-bold text-on-surface-variant">{{ row.label }}</span>
                </div>
                <div class="flex items-center gap-2">
                  <span class="font-black text-on-surface">{{ row.count.toLocaleString() }}</span>
                  <span class="text-[11px] text-outline w-11 text-right">({{ row.pct }}%)</span>
                </div>
              </div>

              <div class="grid grid-cols-2 gap-2 pt-2 border-t border-surface-container-high/40 text-[11px]">
                <div class="px-3 py-1.5 rounded-lg bg-purple-50 text-purple-800 flex items-center justify-between font-bold">
                  <span>Thẻ hay quên</span>
                  <span>{{ statsData.distribution.leeches }}</span>
                </div>
                <div class="px-3 py-1.5 rounded-lg bg-orange-50 text-orange-800 flex items-center justify-between font-bold">
                  <span>Đánh dấu sao</span>
                  <span>{{ statsData.distribution.starred }}</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        <!-- 14-Day Review Activity Bar Chart -->
        <section class="bg-surface-container-lowest rounded-2xl p-6 border border-outline-variant/20 shadow-sm flex flex-col gap-4 justify-between">
          <div class="flex items-center justify-between pb-3 border-b border-surface-container-high/40">
            <div class="flex items-center gap-2 text-on-surface font-extrabold text-base">
              <span class="material-symbols-outlined text-primary">bar_chart</span>
              <span>Hoạt động ôn tập 14 ngày qua</span>
            </div>
            <div class="flex items-center gap-3 text-[11px] font-bold">
              <span class="flex items-center gap-1 text-emerald-700"><span class="w-2.5 h-2.5 rounded-sm bg-emerald-500"></span>Nhớ</span>
              <span class="flex items-center gap-1 text-rose-700"><span class="w-2.5 h-2.5 rounded-sm bg-rose-500"></span>Quên</span>
            </div>
          </div>

          <div class="flex items-end justify-between gap-1.5 h-44 pt-4">
            <div
              v-for="day in activity14d"
              :key="day.iso_date"
              class="flex-1 flex flex-col items-center h-full justify-end group relative"
              :title="`${day.date}: ${day.success} lượt nhớ, ${day.fail} lượt quên`"
            >
              <span class="text-[9px] font-bold text-outline mb-1 opacity-0 group-hover:opacity-100 transition-opacity">
                {{ day.total }}
              </span>
              <div class="w-full max-w-[22px] flex flex-col justify-end rounded-t-md overflow-hidden bg-surface-container-low/60" :style="{ height: '120px' }">
                <div
                  v-if="day.fail > 0"
                  class="w-full bg-rose-400 transition-all duration-500"
                  :style="{ height: `${(day.fail / maxDailyReviews) * 100}%` }"
                ></div>
                <div
                  v-if="day.success > 0"
                  class="w-full bg-emerald-500 transition-all duration-500"
                  :style="{ height: `${(day.success / maxDailyReviews) * 100}%` }"
                ></div>
              </div>
              <span class="text-[9px] text-outline mt-1.5 font-mono">{{ day.date.slice(0, 5) }}</span>
            </div>
          </div>

          <!-- Memory Tiers Horizontal Bar -->
          <div class="pt-3 border-t border-surface-container-high/40 flex flex-col gap-2">
            <div class="flex items-center justify-between text-xs font-bold">
              <span class="text-on-surface-variant">Phân bố độ bền trí nhớ (thẻ đã học)</span>
              <span class="text-primary">{{ statsData.learned.total_learned }} thẻ</span>
            </div>
            <div class="w-full h-3 rounded-full bg-surface-container-low overflow-hidden flex">
              <div v-if="tierPct('tier1') > 0" class="bg-amber-300 h-full" :style="{ width: tierPct('tier1') + '%' }" title="Mới nhớ (<1 ngày)"></div>
              <div v-if="tierPct('tier2') > 0" class="bg-amber-500 h-full" :style="{ width: tierPct('tier2') + '%' }" title="Đang nhớ (1-7 ngày)"></div>
              <div v-if="tierPct('tier3') > 0" class="bg-emerald-400 h-full" :style="{ width: tierPct('tier3') + '%' }" title="Khá vững (8-21 ngày)"></div>
              <div v-if="tierPct('tier4') > 0" class="bg-emerald-600 h-full" :style="{ width: tierPct('tier4') + '%' }" title="Vững (22-60 ngày)"></div>
              <div v-if="tierPct('tier5') > 0" class="bg-blue-600 h-full" :style="{ width: tierPct('tier5') + '%' }" title="Nhớ lâu (>60 ngày)"></div>
            </div>
          </div>
        </section>
      </div>

      <!-- 3. TỪ ĐÃ HỌC (Learned Cards Matrix Grid) -->
      <section class="bg-surface-container-lowest rounded-2xl p-6 border border-outline-variant/20 shadow-sm flex flex-col gap-4">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-surface-container-high/40">
          <div class="flex items-center gap-2 text-on-surface font-extrabold text-base">
            <span class="material-symbols-outlined text-secondary">grid_view</span>
            <span>Chi tiết các thẻ đã học</span>
            <span class="text-xs font-bold text-outline">
              ({{ statsData.learned.total_learned }} / {{ statsData.learned.total_cards }} thẻ)
            </span>
          </div>

          <div class="text-[11px] text-outline font-semibold">
            Bấm vào từng thẻ để xem nội dung và lịch sử ghi nhớ
          </div>
        </div>

        <div class="flex flex-wrap items-center gap-3 text-xs py-1">
          <div class="flex items-center gap-1.5 font-bold">
            <span class="w-6 h-1.5 rounded-full bg-amber-300"></span>
            <span class="text-on-surface-variant">Mới nhớ (&lt;1 ngày):</span>
            <span class="text-on-surface">{{ statsData.learned.tier_counts.tier1 }}</span>
          </div>

          <div class="flex items-center gap-1.5 font-bold">
            <span class="w-6 h-1.5 rounded-full bg-amber-500"></span>
            <span class="text-on-surface-variant">Đang nhớ (1–7 ngày):</span>
            <span class="text-on-surface">{{ statsData.learned.tier_counts.tier2 }}</span>
          </div>

          <div class="flex items-center gap-1.5 font-bold">
            <span class="w-6 h-1.5 rounded-full bg-emerald-400"></span>
            <span class="text-on-surface-variant">Khá vững (8–21 ngày):</span>
            <span class="text-on-surface">{{ statsData.learned.tier_counts.tier3 }}</span>
          </div>

          <div class="flex items-center gap-1.5 font-bold">
            <span class="w-6 h-1.5 rounded-full bg-emerald-600"></span>
            <span class="text-on-surface-variant">Vững (22–60 ngày):</span>
            <span class="text-on-surface">{{ statsData.learned.tier_counts.tier4 }}</span>
          </div>

          <div class="flex items-center gap-1.5 font-bold">
            <span class="w-6 h-1.5 rounded-full bg-blue-600"></span>
            <span class="text-on-surface-variant">Nhớ lâu (&gt;60 ngày):</span>
            <span class="text-on-surface">{{ statsData.learned.tier_counts.tier5 }}</span>
          </div>
        </div>

        <div v-if="statsData.learned.cards.length === 0" class="p-12 text-center text-outline">
          <span class="material-symbols-outlined text-3xl mb-1">sentiment_neutral</span>
          <p class="text-xs font-semibold">Chưa có thẻ nào được học trong bộ thẻ này. Hãy bắt đầu phiên học ngay!</p>
        </div>

        <div v-else class="grid grid-cols-3 sm:grid-cols-5 md:grid-cols-8 lg:grid-cols-10 gap-2.5 pt-2">
          <div
            v-for="item in statsData.learned.cards"
            :key="item.card_id"
            @click="openCardModal(item.card_id)"
            class="h-16 rounded-xl bg-surface-container-low/40 border border-outline-variant/20 hover:border-primary/50 hover:bg-surface-container transition-all cursor-pointer flex flex-col justify-between p-2 text-center group shadow-sm active:scale-95"
            :title="`${item.front_text} · Khoảng cách: ${item.ivl} ngày`"
          >
            <div class="my-auto font-bold text-xs text-on-surface truncate group-hover:text-primary transition-colors">
              {{ item.front_text }}
            </div>
            <div class="w-full h-1 rounded-full transition-all" :class="tierColorClass(item.tier)"></div>
          </div>
        </div>
      </section>
    </div>

    <!-- Card Detail Modal -->
    <div
      v-if="activeCardDetail"
      class="fixed inset-0 bg-on-surface/40 backdrop-blur-sm z-50 flex items-center justify-center p-4"
    >
      <div class="bg-surface-container-lowest rounded-2xl p-6 max-w-lg w-full border border-outline-variant/30 shadow-2xl flex flex-col gap-4">
        <div class="flex items-center justify-between pb-3 border-b border-surface-container-high/40">
          <div class="flex items-center gap-2">
            <span class="material-symbols-outlined text-primary text-xl">style</span>
            <h2 class="font-bold text-base text-on-surface">Chi tiết thẻ #{{ activeCardDetail.id }}</h2>
          </div>
          <button @click="activeCardDetail = null" class="text-outline hover:text-on-surface">
            <span class="material-symbols-outlined text-lg">close</span>
          </button>
        </div>

        <div class="p-4 rounded-xl bg-surface-container-low/40 border border-outline-variant/20 text-center max-h-48 overflow-y-auto">
          <div class="text-xs font-bold uppercase text-outline mb-1">Mặt trước</div>
          <div v-html="sanitizeCardHtml(activeCardDetail.rendered?.front_html)" @click="handleAnkiHtmlClick" class="text-sm font-semibold text-on-surface"></div>
          <div class="text-xs font-bold uppercase text-outline mt-3 mb-1">Mặt sau</div>
          <div v-html="sanitizeCardHtml(activeCardDetail.rendered?.back_html)" @click="handleAnkiHtmlClick" class="text-xs text-on-surface-variant"></div>
        </div>

        <div class="grid grid-cols-4 gap-2 text-center text-xs">
          <div class="p-2 rounded-xl bg-surface-container-low">
            <span class="text-outline text-[10px]">Khoảng cách</span>
            <div class="font-bold text-on-surface">{{ activeCardDetail.ivl }} ngày</div>
          </div>
          <div class="p-2 rounded-xl bg-surface-container-low">
            <span class="text-outline text-[10px]">Số lần ôn</span>
            <div class="font-bold text-on-surface">{{ activeCardDetail.reps }} lần</div>
          </div>
          <div class="p-2 rounded-xl bg-surface-container-low">
            <span class="text-outline text-[10px]">Số lần quên</span>
            <div class="font-bold text-on-surface">{{ activeCardDetail.lapses }}</div>
          </div>
          <div class="p-2 rounded-xl bg-surface-container-low">
            <span class="text-outline text-[10px]">Độ dễ</span>
            <div class="font-bold text-on-surface">{{ Math.round(activeCardDetail.factor / 10) }}%</div>
          </div>
        </div>

        <div class="flex items-center justify-between pt-3 border-t border-surface-container-high mt-1">
          <router-link
            :to="`/study?deck_id=${deckId}`"
            class="px-4 py-2 rounded-xl bg-primary text-on-primary text-xs font-bold hover:bg-primary-container transition-colors"
          >
            Học ngay
          </router-link>

          <button
            @click="activeCardDetail = null"
            class="px-4 py-2 rounded-xl text-xs font-bold text-outline hover:bg-surface-container"
          >
            Đóng
          </button>
        </div>
      </div>
    </div>

    <!-- Guide Modal -->
    <div
      v-if="showGuideModal"
      class="fixed inset-0 bg-on-surface/40 backdrop-blur-sm z-50 flex items-center justify-center p-4"
    >
      <div class="bg-surface-container-lowest rounded-2xl p-6 max-w-md w-full border border-outline-variant/30 shadow-2xl flex flex-col gap-4">
        <div class="flex items-center justify-between pb-2 border-b border-surface-container-high/40">
          <h2 class="font-bold text-base text-on-surface flex items-center gap-1.5">
            <span class="material-symbols-outlined text-primary">menu_book</span>
            <span>Hướng dẫn đọc biểu đồ thống kê</span>
          </h2>
          <button @click="showGuideModal = false" class="text-outline hover:text-on-surface">
            <span class="material-symbols-outlined text-lg">close</span>
          </button>
        </div>

        <div class="text-xs text-on-surface-variant flex flex-col gap-2.5 leading-relaxed">
          <p>
            Biểu đồ tròn hiển thị tỷ lệ các trạng thái rời nhau của toàn bộ thẻ trong bộ thẻ: <strong>Mới</strong>, <strong>Đang học</strong>, <strong>Ôn tập</strong> và <strong>Học lại</strong>.
          </p>
          <p><strong>5 cấp độ bền trí nhớ:</strong></p>
          <ul class="list-disc pl-5 space-y-1">
            <li><strong class="text-amber-600">Mới nhớ:</strong> Khoảng cách ôn &lt; 1 ngày.</li>
            <li><strong class="text-amber-500">Đang nhớ:</strong> Khoảng cách ôn 1–7 ngày.</li>
            <li><strong class="text-emerald-500">Khá vững:</strong> Khoảng cách ôn 8–21 ngày.</li>
            <li><strong class="text-emerald-700">Vững:</strong> Khoảng cách ôn 22–60 ngày.</li>
            <li><strong class="text-blue-700">Nhớ lâu:</strong> Khoảng cách ôn &gt; 60 ngày.</li>
          </ul>
        </div>

        <div class="flex justify-end pt-2">
          <button
            @click="showGuideModal = false"
            class="px-5 py-2 rounded-xl bg-primary text-on-primary text-xs font-bold"
          >
            Đã hiểu
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue';
import { sanitizeCardHtml, handleAnkiHtmlClick } from '../utils/ankiHtml';
import { useRoute } from 'vue-router';
import api from '../api/client';
import type { DailyActivityPoint } from '../types';

const CIRCUMFERENCE = 2 * Math.PI * 38; // ~238.76

const route = useRoute();
const deckId = computed(() => Number(route.params.id) || 1);

const statsData = ref<any>(null);
const isLoading = ref(true);
const errorMessage = ref('');
const showGuideModal = ref(false);
const activeCardDetail = ref<any>(null);

onMounted(fetchStats);

async function fetchStats() {
  isLoading.value = true;
  errorMessage.value = '';
  try {
    const res = await api.get(`/stats/deck/${deckId.value}`);
    statsData.value = res.data;
  } catch (err: any) {
    errorMessage.value = err.response?.data?.detail || 'Không thể tải thống kê cho bộ thẻ này.';
  } finally {
    isLoading.value = false;
  }
}

async function openCardModal(cardId: number) {
  try {
    const res = await api.get(`/cards/${cardId}`);
    activeCardDetail.value = res.data;
  } catch {
    // ignore
  }
}

function tierColorClass(tier: number) {
  switch (tier) {
    case 1: return 'bg-amber-300';
    case 2: return 'bg-amber-500';
    case 3: return 'bg-emerald-400';
    case 4: return 'bg-emerald-600';
    case 5: return 'bg-blue-600';
    default: return 'bg-slate-300';
  }
}

function tierPct(key: 'tier1' | 'tier2' | 'tier3' | 'tier4' | 'tier5'): number {
  const learned = statsData.value?.learned?.total_learned || 0;
  if (!learned) return 0;
  const val = statsData.value?.learned?.tier_counts?.[key] || 0;
  return (val / learned) * 100;
}

const statusLegendRows = computed(() => {
  if (!statsData.value) return [];
  const dist = statsData.value.distribution;
  const items = [
    { label: 'Mới (chưa học)', count: dist.new || 0, color: '#94a3b8' },
    { label: 'Đang học', count: dist.learning || 0, color: '#f59e0b' },
    { label: 'Ôn tập (đã qua bước học)', count: dist.review || 0, color: '#10b981' },
    { label: 'Học lại (từng quên)', count: dist.relearning || 0, color: '#f43f5e' },
  ];
  const sumStates = Math.max(1, items.reduce((acc, i) => acc + i.count, 0));
  return items.map((i) => ({
    ...i,
    pct: ((i.count / sumStates) * 100).toFixed(1),
  }));
});

const donutSlices = computed(() => {
  const rows = statusLegendRows.value.filter((r) => r.count > 0);
  const sumStates = Math.max(1, rows.reduce((acc, r) => acc + r.count, 0));
  let accumulated = 0;
  return rows.map((r) => {
    const dashLength = (r.count / sumStates) * CIRCUMFERENCE;
    const offset = -accumulated;
    accumulated += dashLength;
    return {
      label: r.label,
      color: r.color,
      dashLength,
      offset,
    };
  });
});

const activity14d = computed<DailyActivityPoint[]>(() => {
  return statsData.value?.daily_activity_14d || [];
});

const maxDailyReviews = computed(() => {
  const maxVal = Math.max(1, ...activity14d.value.map((d) => d.total));
  return maxVal;
});
</script>
