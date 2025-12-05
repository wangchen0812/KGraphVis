<template>
  <div class="cross-time-chat-container">
    <!-- 模式切换头部 -->
    <div class="mode-header">
      <h3>跨时空互动</h3>
      <div class="mode-tabs">
        <button 
          @click="currentMode = 'single'" 
          :class="['mode-tab', { active: currentMode === 'single' }]"
        >
          单人对话
        </button>
        <button 
          @click="currentMode = 'group'" 
          :class="['mode-tab', { active: currentMode === 'group' }]"
        >
          群聊互动
        </button>
      </div>
    </div>

    <!-- 单人对话模式 -->
    <div v-if="currentMode === 'single'" class="single-chat-mode">
      <SinglePersonChat :excludedPersons="excludedPersons"/>
    </div>

    <!-- 群聊模式 -->
    <div v-if="currentMode === 'group'" class="group-chat-mode">
      <GroupChat :excludedPersons="excludedPersons"/>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import SinglePersonChat from './SinglePersonChat.vue';
import GroupChat from './GroupChat.vue';

// 当前模式：single 或 group
const currentMode = ref('group');
// 排除的历史人物
const excludedPersons = ['毛泽东', '周恩来', '朱德', '刘少奇', '邓小平', '李先念', '彭德怀', '陈毅', '贺龙', '刘伯承', '徐向前', '聂荣臻', '叶剑英', '罗荣桓', '李大钊', '瞿秋白', '方志敏', '叶挺', '项英', '博古', '张太雷', '恽代英', '夏明翰', '向警予', '任弼时', '董必武', '林彪', '王震', '陈赓', '粟裕', '黄克诚', '谭政', '萧劲光', '王树声', '陈锡联', '许世友', '杨勇', '杨得志', '韩先楚', '刘亚楼', '邓华', '陈再道', '王宏坤', '苏振华', '刘震', '陈士榘', '王建安', '李聚奎', '杨成武', '彭绍辉', '张云逸', '萧克', '王新亭', '傅钟', '傅秋涛', '王平', '吕正操', '洪学智', '周士第', '郭天民', '周纯全', '李涛', '李天佑', '杨至成', '陈伯钧', '钟期光', '唐亮', '韦国清', '乌兰夫', '张宗逊', '刘志丹', '左权', '彭雪枫', '罗炳辉', '杨靖宇', '赵尚志', '赵一曼', '江竹筠', '刘胡兰', '董存瑞', '黄继光', '邱少云', '杨根思', '罗盛教', '雷锋', '王进喜', '焦裕禄', '孔繁森', '钱学森', '邓稼先', '李四光', '华罗庚', '茅以升', '鲁迅', '郭沫若', '老舍', '巴金', '梅兰芳', '徐悲鸿', '齐白石', '冼星海', '聂耳', '蔡和森', '向忠发', '顾顺章', '张国焘', '高岗', '饶漱石', '林伯渠', '吴玉章', '徐特立', '谢觉哉', '续范亭', '李鼎铭'];

onMounted(() => {
  console.log('✅ CrossTimeChat 组件已成功加载');
});
</script>

<style scoped>
.cross-time-chat-container {
  display: flex;
  flex-direction: column;
  height: 100%;
  background-color: var(--bg-secondary);
  border-radius: 8px;
  overflow: hidden;
}

.mode-header {
  padding: 16px;
  background-color: var(--bg-primary);
  border-bottom: 1px solid var(--border-color);
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.mode-header h3 {
  margin: 0;
  color: var(--text-primary);
  font-size: 18px;
}

.mode-tabs {
  display: flex;
  gap: 8px;
}

.mode-tab {
  padding: 8px 20px;
  border: 1px solid var(--border-color);
  background-color: var(--bg-secondary);
  color: var(--text-secondary);
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s;
  font-size: 14px;
}

.mode-tab:hover {
  background-color: var(--bg-hover);
}

.mode-tab.active {
  background-color: var(--primary-color);
  border-color: var(--primary-color);
  color: var(--text-primary);
}

.single-chat-mode,
.group-chat-mode {
  flex: 1;
  overflow: hidden;
}
</style>
