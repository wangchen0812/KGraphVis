<template>
  <div class="group-chat-container">
    <!-- 顶部工具栏（仅在非群聊对话界面显示） -->
    <div v-if="!currentGroupId" class="chat-toolbar">
      <button @click="startNewGroup" class="toolbar-btn" title="创建新群聊">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M12 5v14M5 12h14" />
        </svg>
        <span>新群聊</span>
      </button>
      <button @click="showGroupList = !showGroupList" class="toolbar-btn" title="群聊列表" :disabled="Object.keys(allGroups).length === 0">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M3 12h18M3 6h18M3 18h18" />
        </svg>
        <span>群聊列表</span>
      </button>
    </div>

    <!-- 群聊列表侧边栏（在所有界面都可显示） -->
    <div v-if="showGroupList" class="group-list-sidebar">
      <div class="sidebar-header">
        <h4>群聊列表</h4>
        <button @click="showGroupList = false" class="btn-close">×</button>
      </div>
      <div class="group-list-content">
        <div
          v-for="group in sortedGroups"
          :key="group.id"
          @click="switchGroup(group.id)"
          :class="['group-list-item', { active: group.id === currentGroupId }]"
        >
          <div class="group-info">
            <div class="group-name">
              <span>{{ getGroupDisplayName(group) }}</span>
              <button @click.stop="editGroupName(group)" class="edit-group-name-btn" title="编辑群聊名称">✏️</button>
            </div>
            <div class="group-last-msg">{{ group.persons.map(p => p.name).join('、') }}</div>
            <div class="group-last-msg">{{ getLastGroupMessage(group) }}</div>
          </div>
        </div>
        <div v-if="Object.keys(allGroups).length === 0" class="no-groups">
          暂无群聊记录
        </div>
      </div>
      <button @click="confirmDeleteAllGroups" class="btn-delete-all">清空所有群聊</button>
    </div>

    <!-- 如果还没有创建群聊，显示欢迎界面或人物选择界面 -->
    <div v-if="!currentGroupId" class="create-group-view">
      <!-- 欢迎界面：点击按钮开始创建 -->
      <div v-if="!showPersonSelector" class="welcome-screen">
        <div class="welcome-content">
          <h2>群聊互动</h2>
          <p class="welcome-desc">与多位历史人物同时对话，体验跨时空的思想碰撞</p>
          <button @click="showPersonSelector = true" class="btn-start-create">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="width: 24px; height: 24px; margin-right: 8px;">
              <path d="M12 5v14M5 12h14" />
            </svg>
            创建新群聊
          </button>
          <div class="feature-list">
            <!-- <div class="feature-item">
              <span class="feature-icon">👥</span>
              <span>选择多位人物参与对话</span>
            </div>
            <div class="feature-item">
              <span class="feature-icon">💬</span>
              <span>AI智能协调发言顺序</span>
            </div>
            <div class="feature-item">
              <span class="feature-icon">💾</span>
              <span>对话记录自动保存</span>
            </div> -->
          </div>
        </div>
      </div>

      <!-- 人物选择界面 -->
      <div v-else class="person-selector-view">
        <div class="create-header">
          <button @click="showPersonSelector = false" class="btn-back">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M19 12H5M12 19l-7-7 7-7" />
            </svg>
          </button>
          <div class="header-title">
            <h3>创建群聊</h3>
            <p>选择多位历史人物，开启跨时空对话</p>
          </div>
          <!-- 创建按钮 -->
        <div class="create-footer">
          <button 
            @click="createGroup" 
            :disabled="selectedPersons.length < 2"
            class="create-btn"
          >
            确认创建
          </button>
        </div>
        </div>

        <!-- 搜索框 -->
        <div class="search-box">
        <input 
          v-model="searchQuery" 
          type="text" 
          placeholder="搜索人物姓名或别名..." 
          class="search-input"
        />
      </div>

      <!-- 已选择的人物 -->
      <div v-if="selectedPersons.length > 0" class="selected-persons">
        <h4>已选择 ({{ selectedPersons.length }}人)</h4>
        <div class="selected-list">
          <div v-for="person in selectedPersons" :key="getPersonUniqueKey(person)" class="selected-person-tag">
            {{ person.name }}
            <button @click="removePerson(person)" class="remove-btn">×</button>
          </div>
        </div>
      </div>

      <!-- 人物列表 -->
      <div class="persons-list">
        <div v-if="loading" class="loading-state">
          <div class="spinner"></div>
          <p>加载中...</p>
        </div>
        <div v-else-if="filteredPersons.length === 0" class="empty-state">
          <p>未找到匹配的人物</p>
        </div>
        <div v-else class="person-grid">
          <div 
            v-for="person in filteredPersons" 
            :key="getPersonUniqueKey(person)"
            @click="togglePerson(person)"
            :class="['person-card', { selected: isPersonSelected(person) }]"
          >
            <img :src="getPersonAvatar(person.name, person.birth_place, person.birth_date)" class="person-avatar" @error="handleAvatarError" />
            <div class="person-name">{{ person.name }}</div>
            <div v-if="person.aliases && person.aliases.length > 0" class="person-alias">
              {{ Array.isArray(person.aliases) ? person.aliases[0] : person.aliases }}
            </div>
          </div>
        </div>
      </div>

        
      </div>
    </div>

    <!-- 群聊对话界面 -->
    <div v-else class="group-chat-view">
      <!-- 群聊头部 -->
      <div class="group-header">
        <button @click="exitGroup" class="btn-icon" title="返回">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M19 12H5M12 19l-7-7 7-7" />
          </svg>
        </button>
        <div class="group-title">
          <h4>
            <span v-if="currentGroupId && allGroups[currentGroupId]">
              {{ getGroupDisplayName(allGroups[currentGroupId]) }}({{ currentGroupPersons.length + 1 }}人)
            </span>
            <button @click="editGroupName(allGroups[currentGroupId])" class="edit-group-name-btn" title="编辑群聊名称">✏️</button>
          </h4>
          <p>群聊成员：{{ currentGroupPersons.slice(0, 6).map(p => p.name).join('、') }}<span v-if="currentGroupPersons.length > 6">等{{ currentGroupPersons.length }}人</span>、主持人</p>
        </div>
        <button @click="showGroupList = !showGroupList" class="btn-icon" title="群聊列表">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M3 12h18M3 6h18M3 18h18" />
          </svg>
        </button>
        <button @click="showDeleteConfirm = true" class="btn-icon" title="删除群聊">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
          </svg>
        </button>
      </div>

      <!-- 删除确认对话框 -->
      <div v-if="showDeleteConfirm" class="modal-overlay" @click="showDeleteConfirm = false">
        <div class="modal-content" @click.stop>
          <h3>删除确认</h3>
          <p>确定要删除这个群聊的所有记录吗？</p>
          <div class="modal-actions">
            <button @click="showDeleteConfirm = false" class="btn-cancel">取消</button>
            <button @click="deleteGroup" class="btn-confirm">确定</button>
          </div>
        </div>
      </div>

      <!-- 消息区域 -->
      <div class="group-messages" ref="messagesContainer">
        <div 
          v-for="(msg, index) in currentGroupMessages" 
          :key="index" 
          :class="['message-wrapper', { 'user-message': msg.speaker === '用户' }]"
        >
          <!-- 其他人物：头像在左侧，气泡在右侧 -->
          <template v-if="msg.speaker !== '用户'">
            <img 
              :src="getMessageAvatar(msg.speaker, msg.speaker_info)" 
              class="avatar" 
              @error="handleAvatarError" 
            />
            <div class="message-bubble">
              <div class="speaker-name">{{ msg.speaker }}</div>
              <div class="message-content" v-html="formatMessage(msg.content)"></div>
              <div class="message-time">{{ formatTime(msg.timestamp) }}</div>
            </div>
          </template>
          <!-- 用户：气泡在左侧，头像在右侧 -->
          <template v-else>
            <div class="message-bubble">
              <div class="speaker-name">主持人</div>
              <div class="message-content" v-html="formatMessage(msg.content)"></div>
              <div class="message-time">{{ formatTime(msg.timestamp) }}</div>
            </div>
            <img 
              :src="getMessageAvatar(msg.speaker)" 
              class="avatar user-avatar" 
              @error="handleAvatarError" 
            />
          </template>
        </div>

        <!-- 加载状态 -->
        <div v-if="isLoading" class="loading-messages">
          <div v-if="loadingMessage" class="progress-message">{{ loadingMessage }}</div>
          <div v-if="currentSpeaker && currentActorMessage" class="current-speaker">
            <img :src="getMessageAvatar(currentSpeaker, currentActorMessage.speaker_info)" class="avatar" @error="handleAvatarError" />
            <div class="message-bubble streaming">
              <div class="speaker-name">{{ currentSpeaker }}</div>
              <div class="message-content" v-html="formatMessage(streamingContent)"></div>
              <div class="typing-cursor">|</div>
            </div>
          </div>
        </div>
      </div>

      <!-- 输入区域 -->
      <div class="group-input-area">
        <textarea
          v-model="userInput"
          @keydown.enter.exact.prevent="sendMessage"
          placeholder="输入您的问题，与历史人物们讨论..."
          rows="3"
          :disabled="isLoading"
        ></textarea>
        <button @click="sendMessage" :disabled="isLoading || !userInput.trim()" class="btn-send">
          <svg viewBox="0 0 24 24" fill="currentColor">
            <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z" />
          </svg>
        </button>
      </div>
    </div>

    <!-- 编辑群聊名称弹窗 -->
    <div v-if="showEditNameModal" class="modal-overlay" @click="cancelEditGroupName">
      <div class="modal-content" @click.stop>
        <h3>编辑群聊名称</h3>
        <input v-model="editNameValue" type="text" placeholder="请输入群聊名称" class="edit-group-name-input" />
        <div class="modal-actions">
          <button @click="cancelEditGroupName" class="btn-cancel">取消</button>
          <button @click="confirmEditGroupName" class="btn-confirm">保存</button>
        </div>
      </div>
    </div>

    <!-- 群聊初始化加载提示 -->
    <div v-if="isInitializingGroup" class="loading-overlay">
      <div class="spinner"></div>
      <p>正在初始化群聊，请稍候...</p>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick } from 'vue';
import MarkdownIt from 'markdown-it';

const md = new MarkdownIt();

// 状态管理
const loading = ref(false);
const allPersons = ref([]);
const searchQuery = ref('');
const selectedPersons = ref([]);
const currentGroupId = ref('');
const currentGroupPersons = ref([]);
const allGroups = ref({});
const userInput = ref('');
const isLoading = ref(false);
const loadingMessage = ref('');
const currentSpeaker = ref('');
const streamingContent = ref('');
const currentActorMessage = ref(null); // 当前正在构建的消息对象（响应式）
const messagesContainer = ref(null);
const showDeleteConfirm = ref(false);
const showGroupList = ref(false);
const showPersonSelector = ref(false);
const isInitializingGroup = ref(false); // 群聊初始化加载状态

// 默认头像
// const userAvatar_GroupChat = new URL('../assets/person/群聊主持人.jpg', import.meta.url).href;
const userAvatar_GroupChat = new URL('../assets/person/葛星彤头像.jpg', import.meta.url).href;
const userAvatar = new URL('../assets/person/default.jpg', import.meta.url).href;
const defaultPersonAvatar = new URL('../assets/person/default.jpg', import.meta.url).href;

// 本地存储键
const STORAGE_KEY = 'group_chat_history';

// 当前群聊的消息
const currentGroupMessages = computed(() => {
  return allGroups.value[currentGroupId.value]?.messages || [];
});
const props = defineProps({
excludedPersons: {
    type: Array,
    default: () => ['毛泽东', '周恩来', '朱德', '刘少奇', '邓小平', '李先念', '彭德怀', '陈毅', '贺龙', '刘伯承', '徐向前', '聂荣臻', '叶剑英', '罗荣桓', '李大钊', '瞿秋白', '方志敏', '叶挺', '项英', '博古', '张太雷', '恽代英', '夏明翰', '向警予', '任弼时', '董必武', '林彪', '王震', '陈赓', '粟裕', '黄克诚', '谭政', '萧劲光', '王树声', '陈锡联', '许世友', '杨勇', '杨得志', '韩先楚', '刘亚楼', '邓华', '陈再道', '王宏坤', '苏振华', '刘震', '陈士榘', '王建安', '李聚奎', '杨成武', '彭绍辉', '张云逸', '萧克', '王新亭', '傅钟', '傅秋涛', '王平', '吕正操', '洪学智', '周士第', '郭天民', '周纯全', '李涛', '李天佑', '杨至成', '陈伯钧', '钟期光', '唐亮', '韦国清', '乌兰夫', '张宗逊', '刘志丹', '左权', '彭雪枫', '罗炳辉', '杨靖宇', '赵尚志', '赵一曼', '江竹筠', '刘胡兰', '董存瑞', '黄继光', '邱少云', '杨根思', '罗盛教', '雷锋', '王进喜', '焦裕禄', '孔繁森', '钱学森', '邓稼先', '李四光', '华罗庚', '茅以升', '鲁迅', '郭沫若', '老舍', '巴金', '梅兰芳', '徐悲鸿', '齐白石', '冼星海', '聂耳', '蔡和森', '向忠发', '顾顺章', '张国焘', '高岗', '饶漱石', '林伯渠', '吴玉章', '徐特立', '谢觉哉', '续范亭', '李鼎铭']
  }
});


// 过滤后的人物列表
const filteredPersons = computed(() => {
  if (!searchQuery.value.trim()) return allPersons.value.filter(person => !props.excludedPersons.includes(person.name));
  
  const query = searchQuery.value.toLowerCase();
  return allPersons.value.filter(person => {
    const nameMatch = person.name.toLowerCase().includes(query);
    const aliasMatch = person.aliases && (
      Array.isArray(person.aliases) 
        ? person.aliases.some(alias => alias.toLowerCase().includes(query))
        : person.aliases.toLowerCase().includes(query)
    );
    return (nameMatch || aliasMatch) && !props.excludedPersons.includes(person.name);
  });
});

// 按创建时间排序的群聊列表
const sortedGroups = computed(() => {
  return Object.values(allGroups.value).sort((a, b) => {
    return new Date(b.createdAt) - new Date(a.createdAt);
  });
});

// 初始化
onMounted(async () => {
  await loadPersons();
  loadGroupsFromStorage();
});

// 加载可选人物列表（带前端缓存，2小时）
async function loadPersons() {
  loading.value = true;
  try {
    const CACHE_KEY = 'group_chat_candidates_cache';
    const CACHE_DURATION = 2 * 60 * 60 * 10; // 20小时（毫秒）
    
    // 1. 尝试从前端缓存读取
    const cachedData = localStorage.getItem(CACHE_KEY);
    if (cachedData) {
      try {
        const parsed = JSON.parse(cachedData);
        const cacheTime = parsed.timestamp || 0;
        const now = Date.now();
        
        // 检查缓存是否过期
        if (now - cacheTime < CACHE_DURATION) {
          console.log('✅ 从前端缓存加载候选人物列表');
          allPersons.value = parsed.persons;
          loading.value = false;
          return;
        } else {
          console.log('⏰ 前端缓存已过期，重新请求');
          localStorage.removeItem(CACHE_KEY);
        }
      } catch (e) {
        console.warn('解析缓存失败，清除缓存:', e);
        localStorage.removeItem(CACHE_KEY);
      }
    }
    
    // 2. 缓存不存在或已过期，从后端获取
    console.log('🌐 从后端加载候选人物列表');
    const apiUrl = import.meta.env.VITE_API_URL;
    const response = await fetch(`${apiUrl}/api/persons/group-chat-candidates`);
    const result = await response.json();
    
    if (result.success) {
      // 去重处理：使用完整标识（姓名+出生地+出生日期）去重
      const uniquePersonsMap = new Map();
      result.persons.forEach(person => {
        const key = `${person.name}_${person.birth_place || ''}_${person.birth_date || ''}`;
        if (!uniquePersonsMap.has(key)) {
          uniquePersonsMap.set(key, person);
        }
      });
      allPersons.value = Array.from(uniquePersonsMap.values());
      
      // 3. 保存到前端缓存（保存去重后的数据）
      const cacheData = {
        timestamp: Date.now(),
        persons: allPersons.value
      };
      localStorage.setItem(CACHE_KEY, JSON.stringify(cacheData));
      console.log(`✅ 已缓存 ${allPersons.value.length} 位候选人物`);
    } else {
      alert('加载人物列表失败');
    }
  } catch (error) {
    console.error('加载人物列表失败:', error);
    alert(`加载失败: ${error.message}`);
  } finally {
    loading.value = false;
  }
}

// 生成人物唯一标识（用于 Vue key 和唯一性判断）
function getPersonUniqueKey(person) {
  return `${person.name}_${person.birth_place || ''}_${person.birth_date || ''}`;
}

// 判断人物是否已选择（使用完整标识区分重名人物）
function isPersonSelected(person) {
  const key = getPersonUniqueKey(person);
  return selectedPersons.value.some(p => getPersonUniqueKey(p) === key);
}

// 切换人物选择状态
function togglePerson(person) {
  if (isPersonSelected(person)) {
    removePerson(person);
  } else {
    selectedPersons.value.push(person);
  }
}

// 移除已选择的人物（使用完整标识区分重名人物）
function removePerson(person) {
  const key = getPersonUniqueKey(person);
  selectedPersons.value = selectedPersons.value.filter(p => getPersonUniqueKey(p) !== key);
}

// 创建群聊
async function createGroup() {
  if (selectedPersons.value.length < 2) {
    alert('请至少选择2位人物');
    return;
  }

  const groupId = `group_${Date.now()}`;
  const apiUrl = import.meta.env.VITE_API_URL;

  try {
    isInitializingGroup.value = true; // 开始初始化状态

    // 调试日志：打印选中的人物完整数据
    console.log('📋 创建群聊，选中的人物数据:', JSON.stringify(selectedPersons.value.map(p => ({
      name: p.name,
      birth_place: p.birth_place,
      birth_date: p.birth_date
    })), null, 2));

    // 调用后端初始化接口，预加载人物背景并缓存（传递完整人物对象以支持重名处理）
    const response = await fetch(`${apiUrl}/ai/group_chat/init`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        group_id: groupId,
        persons: selectedPersons.value.map(p => ({
          name: p.name,
          birth_place: p.birth_place || null,
          birth_date: p.birth_date || null
        }))
      })
    });

    const result = await response.json();

    if (!result.success) {
      console.error('Group chat initialization failed:', result.error);
      alert(`创建群聊失败: ${result.error}`);
      return;
    }

    // 前端创建群聊记录（存储完整人物对象以支持重名处理）
    currentGroupId.value = groupId;
    currentGroupPersons.value = [...selectedPersons.value];

    allGroups.value[groupId] = {
      id: groupId,
      name: '', // 新增群聊名称字段
      persons: selectedPersons.value.map(p => ({
        name: p.name,
        birth_place: p.birth_place || null,
        birth_date: p.birth_date || null,
        aliases: p.aliases || []
      })),
      messages: [],
      createdAt: new Date().toISOString()
    };

    saveGroupsToStorage();
    
    // console.log('✅ 群聊创建成功:', groupId);
    // console.log('✅ currentGroupId.value:', currentGroupId.value);
    // console.log('✅ 群聊成员:', currentGroupPersons.value.map(p => p.name));
    
    // 清空选择状态
    selectedPersons.value = [];
    searchQuery.value = '';
    showPersonSelector.value = false;
    
    // 自动滚动到底部（虽然还没有消息，但确保界面正确初始化）
    await nextTick();
    scrollToBottom();
  } catch (error) {
    console.error('创建群聊失败:', error);
    alert(`创建群聊失败: ${error.message}`);
  } finally {
    isInitializingGroup.value = false; // 结束初始化状态
  }
}

// 退出群聊
function exitGroup() {
  currentGroupId.value = '';
  currentGroupPersons.value = [];
  showPersonSelector.value = false;
}

// 创建新群聊
function startNewGroup() {
  showPersonSelector.value = true;
  currentGroupId.value = '';
  currentGroupPersons.value = [];
}

// 切换群聊
function switchGroup(groupId) {
  currentGroupId.value = groupId;
  // 确保从历史记录恢复完整人物对象（包含 birth_place 和 birth_date）
  const group = allGroups.value[groupId];
  
  // console.log('🔄 切换群聊，从存储恢复人物数据:', JSON.stringify(group.persons, null, 2));
  
  currentGroupPersons.value = group.persons.map(p => ({
    name: p.name,
    birth_place: p.birth_place || null,
    birth_date: p.birth_date || null,
    aliases: p.aliases || []
  }));
  
  // console.log('✅ currentGroupPersons 已更新:', JSON.stringify(currentGroupPersons.value, null, 2));
  
  showGroupList.value = false;
  nextTick(() => scrollToBottom());
}

// 删除群聊
function deleteGroup() {
  delete allGroups.value[currentGroupId.value];
  saveGroupsToStorage();
  showDeleteConfirm.value = false;
  exitGroup();
}

// 确认删除所有群聊
function confirmDeleteAllGroups() {
  if (confirm('确定要删除所有群聊记录吗？此操作不可恢复！')) {
    allGroups.value = {};
    saveGroupsToStorage();
    showGroupList.value = false;
    exitGroup();
  }
}

// 获取群聊最后一条消息
function getLastGroupMessage(group) {
  if (!group.messages || group.messages.length === 0) return '暂无消息';
  const lastMsg = group.messages[group.messages.length - 1];
  const content = lastMsg.content.substring(0, 30);
  return `${lastMsg.speaker}: ${content.length < lastMsg.content.length ? content + '...' : content}`;
}

// 获取群聊名称（优先显示 name，没有则显示成员列表）
function getGroupDisplayName(group) {
//   return group.name && group.name.trim() ? group.name : group.persons.map(p => p.name).join('、');
  return group.name && group.name.trim() ? group.name : '请修改群聊名称';
}

// 编辑群聊名称弹窗相关
import { ref as vueRef } from 'vue';
const showEditNameModal = vueRef(false);
const editNameValue = vueRef('');
let editingGroup = null;

function editGroupName(group) {
  editingGroup = group;
  editNameValue.value = group.name || '';
  showEditNameModal.value = true;
}

function confirmEditGroupName() {
  if (editingGroup) {
    editingGroup.name = editNameValue.value.trim();
    saveGroupsToStorage();
    showEditNameModal.value = false;
    editingGroup = null;
  }
}

function cancelEditGroupName() {
  showEditNameModal.value = false;
  editingGroup = null;
}

// 发送消息
async function sendMessage() {
  if (!userInput.value.trim() || isLoading.value) return;

  const message = userInput.value.trim();
  userInput.value = '';

  // 添加用户消息
  const userMsg = {
    speaker: '用户',
    content: message,
    timestamp: new Date().toISOString()
  };

  allGroups.value[currentGroupId.value].messages.push(userMsg);
  saveGroupsToStorage();

  await nextTick();
  scrollToBottom();

  isLoading.value = true;
  loadingMessage.value = '';
  currentSpeaker.value = '';
  streamingContent.value = '';

  try {
    // console.log('📋 发送消息前，currentGroupPersons.value:', JSON.stringify(currentGroupPersons.value, null, 2));
    
    const apiUrl = import.meta.env.VITE_API_URL;
    // 传递完整人物对象数组（支持重名人物）
    const persons = currentGroupPersons.value.map(p => ({
      name: p.name,
      birth_place: p.birth_place || null,
      birth_date: p.birth_date || null
    }));
    
    // 调试日志：打印发送给后端的人物数据
    // console.log('📤 发送群聊消息，人物数据:', JSON.stringify(persons, null, 2));
    
    const chatHistory = allGroups.value[currentGroupId.value].messages;

    const response = await fetch(`${apiUrl}/ai/group_chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        group_id: currentGroupId.value,
        persons: persons,  // 传递完整人物对象数组
        person_names: persons.map(p => p.name),  // 向后兼容：保留姓名数组
        chat_history: chatHistory,
        user_message: message
      })
    });

    if (!response.ok) {
      throw new Error(`HTTP错误: ${response.status}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split('\n\n');
      buffer = events.pop() || '';

      for (const event of events) {
        if (!event.trim()) continue;

        const lines = event.split('\n');
        let eventData = '';

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            eventData = line.slice(6);
          }
        }

        if (eventData) {
          try {
            const data = JSON.parse(eventData);

            if (data.type === 'speaker_change') {
              // 检测到新人物开始发言
              // console.log(`[前端] 人物切换: ${data.actor}`);
              
              // 如果有上一个角色的消息，先保存
              if (currentActorMessage.value && currentActorMessage.value.content.trim()) {
                allGroups.value[currentGroupId.value].messages.push(currentActorMessage.value);
                saveGroupsToStorage();
                // console.log(`[前端] 保存上一个人物 ${currentActorMessage.value.speaker} 的消息`);
              }
              
              // 初始化新角色消息（使用后端提供的完整人物信息）
              const actorInfo = data.actor_info || getPersonInfo(data.actor);
              currentSpeaker.value = data.actor;
              streamingContent.value = '';
              currentActorMessage.value = {
                speaker: data.actor,
                speaker_info: {
                  name: actorInfo.name,
                  birth_place: actorInfo.birth_place || null,
                  birth_date: actorInfo.birth_date || null
                },
                content: '',
                timestamp: new Date().toISOString()
              };
              
              // console.log(`[前端] 新人物信息:`, actorInfo);
              
              await nextTick();
              scrollToBottom();
              
            } else if (data.type === 'answer_chunk') {
              // 累加当前角色的发言内容
              if (data.actor && data.content) {
                // 确保当前说话人已初始化
                if (!currentActorMessage.value || currentActorMessage.value.speaker !== data.actor) {
                  console.warn(`[前端] 收到 answer_chunk 但当前人物不匹配: ${data.actor} vs ${currentSpeaker.value}`);
                  // 使用后端提供的人物信息（如果有）或查找
                  const actorInfo = data.actor_info || getPersonInfo(data.actor);
                  currentSpeaker.value = data.actor;
                  streamingContent.value = '';
                  currentActorMessage.value = {
                    speaker: data.actor,
                    speaker_info: {
                      name: actorInfo.name,
                      birth_place: actorInfo.birth_place || null,
                      birth_date: actorInfo.birth_date || null
                    },
                    content: '',
                    timestamp: new Date().toISOString()
                  };
                }
                
                streamingContent.value += data.content;
                currentActorMessage.value.content += data.content;
                
                await nextTick();
                scrollToBottom();
              }
              
            } else if (data.type === 'actor_complete') {
              // 当前角色发言完毕
              // console.log(`[前端] 人物 ${data.actor} 发言完成`);
              
              if (currentActorMessage.value && currentActorMessage.value.content.trim()) {
                allGroups.value[currentGroupId.value].messages.push(currentActorMessage.value);
                saveGroupsToStorage();
                // console.log(`[前端] 保存人物 ${currentActorMessage.value.speaker} 的消息: ${currentActorMessage.value.content.substring(0, 50)}...`);
              }
              
              // 重置当前状态
              currentActorMessage.value = null;
              currentSpeaker.value = '';
              streamingContent.value = '';
              
              await nextTick();
              scrollToBottom();
              
            } else if (data.type === 'complete') {
              // 所有角色发言完毕
              // console.log('[前端] 所有人物发言完成');
              loadingMessage.value = '';
              
            } else if (data.type === 'error') {
              // console.error('[前端] 收到错误:', data.error);
              throw new Error(data.error);
            }
          } catch (e) {
            console.error('解析响应失败:', e);
          }
        }
      }
    }

    // 确保最后一个消息也被保存
    if (currentActorMessage.value) {
      allGroups.value[currentGroupId.value].messages.push(currentActorMessage.value);
    }

    saveGroupsToStorage();

  } catch (error) {
    console.error('发送消息失败:', error);
    alert(`发送消息失败: ${error.message}`);
  } finally {
    isLoading.value = false;
    loadingMessage.value = '';
    currentSpeaker.value = '';
    streamingContent.value = '';
    currentActorMessage.value = null;
    await nextTick();
    scrollToBottom();
  }
}

// 获取人物头像（支持重名处理）
// 策略：
// 1. 如果有出生地和日期，先尝试精确匹配完整文件夹名
// 2. 如果精确匹配失败，尝试匹配以"姓名_"开头且包含出生日期的文件夹（模糊匹配重名人物）
// 3. 最后降级到纯姓名文件夹
function getPersonAvatar(personName, birthPlace = null, birthDate = null) {
  const imageModules = import.meta.glob('../assets/person/images/**/*', { eager: true, as: 'url' });
  
  // 1. 如果提供了出生地和出生日期，优先尝试精确匹配
  if (birthPlace && birthDate) {
    // 尝试精确匹配完整文件夹名
    const exactFolderName = `${personName}_${birthPlace}_${birthDate}`;
    let images = Object.keys(imageModules)
      .filter(path => path.includes(`/images/${exactFolderName}/`))
      .sort()
      .map(path => imageModules[path]);
    
    if (images.length > 0) {
      return images[0];
    }
    
    // 精确匹配失败，尝试模糊匹配以"姓名_"开头且包含出生日期的文件夹
    images = Object.keys(imageModules)
      .filter(path => {
        const match = path.match(/\/images\/([^\/]+)\//); 
        if (!match) return false;
        const folderName = match[1];
        return folderName.startsWith(`${personName}_`) && folderName.includes(birthDate);
      })
      .sort()
      .map(path => imageModules[path]);
    
    if (images.length > 0) {
      return images[0];
    }
  }
  
  // 2. 降级到普通姓名格式（精确匹配）
  let images = Object.keys(imageModules)
    .filter(path => {
      const match = path.match(/\/images\/([^\/]+)\//); 
      if (!match) return false;
      const folderName = match[1];
      return folderName === personName;
    })
    .sort()
    .map(path => imageModules[path]);
  
  if (images.length > 0) {
    return images[0];
  }
  
  return defaultPersonAvatar;
}

// 获取完整人物信息（从 selectedPersons 或 currentGroupPersons 中查找）
function getPersonInfo(personName) {
  // 先在当前选中的人物中查找
  let person = selectedPersons.value.find(p => p.name === personName);
  // 如果找不到，在当前群聊的人物中查找
  if (!person) {
    person = currentGroupPersons.value.find(p => p.name === personName);
  }
  // 如果仍然找不到，在所有人物列表中查找
  if (!person) {
    person = allPersons.value.find(p => p.name === personName);
  }
  return person || { name: personName, birth_place: null, birth_date: null };
}

// 获取消息发言人头像（支持重名处理）
// 参数：speaker - 说话人姓名，speakerInfo - 完整人物信息（可选，从消息对象中获取）
function getMessageAvatar(speaker, speakerInfo = null) {
  if (speaker === '用户') {
    return userAvatar_GroupChat;
  }
  
  // 如果消息中包含 speaker_info，直接使用（支持重名人物）
  if (speakerInfo && speakerInfo.name) {
    return getPersonAvatar(speakerInfo.name, speakerInfo.birth_place, speakerInfo.birth_date);
  }
  
  // 向后兼容：如果没有 speaker_info，使用 getPersonInfo 查找
  const personInfo = getPersonInfo(speaker);
  return getPersonAvatar(personInfo.name, personInfo.birth_place, personInfo.birth_date);
}

// 头像加载失败处理
function handleAvatarError(event) {
  event.target.src = defaultPersonAvatar;
}

// 格式化消息
function formatMessage(content) {
  if (!content) return '';
  try {
    return md.render(content);
  } catch (e) {
    return content.replace(/\n/g, '<br>');
  }
}

// 格式化时间
function formatTime(timestamp) {
  const date = new Date(timestamp);
  return date.toLocaleString('zh-CN', {
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  });
}

// 滚动到底部
function scrollToBottom() {
  if (messagesContainer.value) {
    messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight;
  }
}

// 保存到本地存储
function saveGroupsToStorage() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(allGroups.value));
  } catch (e) {
    console.error('保存群聊记录失败:', e);
  }
}

// 从本地存储加载
function loadGroupsFromStorage() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) {
      allGroups.value = JSON.parse(stored);
    }
  } catch (e) {
    console.error('加载群聊记录失败:', e);
    allGroups.value = {};
  }
}
</script>

<style scoped>
.group-chat-container {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--bg-secondary);
}

/* 创建群聊视图 */
.create-group-view {
  display: flex;
  flex-direction: column;
  height: 100%;
}

/* 欢迎界面 */
.welcome-screen {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  padding: 40px;
}

.welcome-content {
  text-align: center;
  max-width: 500px;
}

.welcome-content h2 {
  margin: 0 0 16px 0;
  color: var(--text-primary);
  font-size: 2em;
}

.welcome-desc {
  margin: 0 0 32px 0;
  color: var(--text-secondary);
  font-size: 1.1em;
  line-height: 1.6;
}

.btn-start-create {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 16px 32px;
  background: var(--primary-color);
  color: var(--text-primary);
  border: none;
  border-radius: 12px;
  font-size: 1.1em;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.3s;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  margin-bottom: 40px;
}

.btn-start-create:hover {
  background: var(--primary-color-hover);
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.2);
}

.feature-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
  text-align: left;
}

.feature-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  background: var(--bg-primary);
  border-radius: 8px;
  border: 1px solid var(--border-color);
}

.feature-icon {
  font-size: 1.5em;
}

.feature-item span:last-child {
  color: var(--text-primary);
  font-size: 0.95em;
}

/* 人物选择界面 */
.person-selector-view {
  display: flex;
  flex-direction: column;
  height: 87%;
  padding: 20px;
}

.create-header {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 24px;
}

.btn-back {
  background: transparent;
  border: none;
  cursor: pointer;
  padding: 8px;
  border-radius: 50%;
  color: var(--text-secondary);
  transition: all 0.2s;
  display: flex;
  align-items: center;
  justify-content: center;
}

.btn-back:hover {
  background: var(--bg-hover);
  color: var(--primary-color);
}

.btn-back svg {
  width: 24px;
  height: 24px;
}

.header-title {
  flex: 1;
}

.header-title h3 {
  margin: 0 0 4px 0;
  color: var(--text-primary);
  font-size: 1.5em;
}

.header-title p {
  margin: 0;
  color: var(--text-secondary);
  font-size: 0.95em;
}

.search-box {
  margin-bottom: 16px;
}

.search-input {
  width: 100%;
  padding: 12px 16px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: var(--bg-primary);
  color: var(--text-primary);
  font-size: 0.95em;
}

.search-input:focus {
  outline: none;
  border-color: var(--primary-color);
}

.selected-persons {
  margin-bottom: 16px;
  padding: 12px;
  background: var(--bg-primary);
  border-radius: 8px;
  border: 1px solid var(--border-color);
}

.selected-persons h4 {
  margin: 0 0 8px 0;
  color: var(--text-primary);
  font-size: 0.9em;
}

.selected-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.selected-person-tag {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  background: var(--primary-color);
  color: white;
  border-radius: 16px;
  font-size: 0.85em;
}

.remove-btn {
  background: none;
  border: none;
  color: white;
  font-size: 1.2em;
  cursor: pointer;
  padding: 0;
  width: 18px;
  height: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.remove-btn:hover {
  opacity: 0.8;
}

.persons-list {
  flex: 1;
  overflow-y: auto;
  margin-bottom: 16px;
}

.loading-state, .empty-state {
  text-align: center;
  padding: 60px 20px;
  color: var(--text-muted);
}

.spinner {
  width: 40px;
  height: 40px;
  border: 4px solid var(--border-color);
  border-top-color: var(--primary-color);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
  margin: 0 auto 16px;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.person-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
  gap: 12px;
}

.person-card {
  padding: 12px;
  background: var(--bg-primary);
  border: 2px solid var(--border-color);
  border-radius: 8px;
  text-align: center;
  cursor: pointer;
  transition: all 0.2s;
}

.person-card:hover {
  border-color: var(--primary-color);
  transform: translateY(-2px);
}

.person-card.selected {
  background: var(--primary-color);
  border-color: var(--primary-color);
  color: white;
}

.person-avatar {
  width: 60px;
  height: 60px;
  border-radius: 50%;
  object-fit: cover;
  margin-bottom: 8px;
}

.person-name {
  font-weight: 600;
  font-size: 0.9em;
  margin-bottom: 4px;
}

.person-alias {
  font-size: 0.75em;
  color: var(--text-muted);
}

.person-card.selected .person-alias {
  color: rgba(255, 255, 255, 0.8);
}

.create-footer {
  padding-top: 0px;
  border-top: 1px solid var(--border-color);
  border-bottom: 1px solid var(--border-color);
  border-radius: 8px;
}

.create-btn {
  width: 100%;
  padding: 14px;
  background: var(--primary-color);
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 1em;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}

.create-btn:hover:not(:disabled) {
  background: var(--primary-color-hover);
  transform: translateY(-1px);
}

.create-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* 群聊对话视图 */
.group-chat-view {
  display: flex;
  flex-direction: column;
  height: 100%;
  position: relative;
}

/* 顶部工具栏 */
.chat-toolbar {
  display: flex;
  gap: 8px;
  padding: 12px 16px;
  background: var(--bg-primary);
  border-bottom: 1px solid var(--border-color);
  z-index: 5;
  position: sticky;
  top: 0;
}

.toolbar-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 6px;
  color: var(--text-secondary);
  font-size: 0.9em;
  cursor: pointer;
  transition: all 0.2s;
}

.toolbar-btn:hover:not(:disabled) {
  background: var(--bg-hover);
  border-color: var(--primary-color);
  color: var(--primary-color);
}

.toolbar-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.toolbar-btn svg {
  width: 18px;
  height: 18px;
}

.toolbar-btn span {
  font-weight: 500;
}

/* 群聊列表侧边栏 */
.group-list-sidebar {
  position: fixed;
  bottom: 16px; /* 留出工具栏的空间 */
  right: 0;
  width: 300px;
  height: calc(100vh - 174px); /* 减去工具栏高度，使用视口高度 */
  background: var(--bg-primary);
  border-left: 1px solid var(--border-color);
  z-index: 15; /* 提高层级，确保在所有界面上方 */
  display: flex;
  flex-direction: column;
  box-shadow: -2px 0 8px rgba(0, 0, 0, 0.1);
}

.btn-delete-all {
  margin: 8px;
  padding: 10px;
  background: #ff4444;
  color: white;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-size: 0.9em;
  transition: all 0.2s;
}

.btn-delete-all:hover {
  background: #cc0000;
}

.sidebar-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  border-bottom: 1px solid var(--border-color);
}

.sidebar-header h4 {
  margin: 0;
  font-size: 1em;
  color: var(--text-primary);
}

.btn-close {
  background: transparent;
  border: none;
  font-size: 24px;
  cursor: pointer;
  color: var(--text-secondary);
  padding: 0;
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.btn-close:hover {
  color: var(--text-primary);
}

.group-list-content {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
}

.group-list-item {
  padding: 12px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
  margin-bottom: 4px;
  background: var(--bg-secondary);
}

.group-list-item:hover {
  background: var(--bg-hover);
}

.group-list-item.active {
  background: var(--accent-color);
  color: white;
}

.group-info {
  min-width: 0;
}

.group-name {
  font-weight: 600;
  font-size: 0.9em;
  margin-bottom: 4px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.group-last-msg {
  font-size: 0.85em;
  color: var(--text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.group-list-item.active .group-last-msg {
  color: rgba(255, 255, 255, 0.8);
}

.no-groups {
  text-align: center;
  padding: 40px 20px;
  color: var(--text-muted);
  font-size: 0.9em;
}

.group-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  background: var(--bg-primary);
  border-bottom: 1px solid var(--border-color);
}

.btn-icon {
  background: transparent;
  border: none;
  cursor: pointer;
  padding: 6px;
  border-radius: 4px;
  color: var(--text-secondary);
  transition: all 0.2s;
  display: flex;
  align-items: center;
  justify-content: center;
}

.btn-icon svg {
  width: 20px;
  height: 20px;
}

.btn-icon:hover {
  background: var(--bg-hover);
  color: var(--accent-color);
}

.group-title {
  flex: 1;
}

.group-title h4 {
  margin: 0 0 4px 0;
  font-size: 1em;
  color: var(--text-primary);
}

.group-title p {
  margin: 0;
  font-size: 0.85em;
  color: var(--text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.modal-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 20;
}

.modal-content {
  background: var(--bg-primary);
  padding: 24px;
  border-radius: 8px;
  max-width: 400px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
}

.modal-content h3 {
  margin: 0 0 12px 0;
  color: var(--text-primary);
}

.modal-content p {
  margin: 0 0 20px 0;
  color: var(--text-secondary);
}

.modal-actions {
  display: flex;
  gap: 12px;
  justify-content: flex-end;
}

.btn-cancel, .btn-confirm {
  padding: 8px 16px;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 0.9em;
  transition: all 0.2s;
}

.btn-cancel {
  background: var(--bg-secondary);
  color: var(--text-primary);
}

.btn-cancel:hover {
  background: var(--bg-hover);
}

.btn-confirm {
  background: #ff4444;
  color: white;
}

.btn-confirm:hover {
  background: #cc0000;
}

.group-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.message-wrapper {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

/* 用户消息在右侧 */
.message-wrapper.user-message {
  flex-direction: row;
  justify-content: flex-end;

}

.avatar {
  width: 70px;
  height: 70px;
  border-radius: 50%;
  object-fit: cover;
  flex-shrink: 0;
  order: 0;
}

/* 用户头像在右侧 */
.message-wrapper.user-message .avatar.user-avatar {
  order: 2;
}

.message-bubble {
  background: var(--bg-primary);
  padding: 10px 14px;
  border-radius: 12px;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.1);
  max-width: 80%;
  order: 1;
}

/* 用户消息气泡样式 */
.message-wrapper.user-message .message-bubble {
  background: var(--accent-color);
  color: white;
  border-radius: 12px 12px 0 12px;
}

/* 其他人物消息气泡样式 */
.message-wrapper:not(.user-message) .message-bubble {
  background: var(--bg-primary);
  border-radius: 12px 12px 12px 0;
}

.speaker-name {
  font-weight: 600;
  font-size: 0.85em;
  color: var(--primary-color);
  margin-bottom: 6px;
}

.message-content {
  font-size: 0.95em;
  line-height: 1.5;
  color: var(--text-primary);
  word-wrap: break-word;
}

/* 用户消息内容颜色 */
.message-wrapper.user-message .message-content {
  color: white;
}

.message-time {
  font-size: 0.75em;
  color: var(--text-muted);
  margin-top: 6px;
}

/* 用户消息时间颜色 */
.message-wrapper.user-message .message-time {
  color: rgba(255, 255, 255, 0.8);
  text-align: right;
}

.loading-messages {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.progress-message {
  text-align: center;
  padding: 12px;
  background: var(--bg-primary);
  border-radius: 8px;
  color: var(--text-secondary);
  font-size: 0.9em;
}

.current-speaker {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.message-bubble.streaming {
  position: relative;
}

.typing-cursor {
  display: inline;
  color: var(--primary-color);
  animation: blink 1s infinite;
}

@keyframes blink {
  0%, 50% { opacity: 1; }
  51%, 100% { opacity: 0; }
}

.group-input-area {
  display: flex;
  gap: 12px;
  padding: 16px;
  background: var(--bg-primary);
  border-top: 1px solid var(--border-color);
}

.group-input-area textarea {
  flex: 1;
  padding: 10px 14px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: var(--bg-secondary);
  color: var(--text-primary);
  font-size: 0.95em;
  resize: none;
  font-family: inherit;
}

.group-input-area textarea:focus {
  outline: none;
  border-color: var(--accent-color);
}

.group-input-area textarea:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.btn-send {
  padding: 10px 16px;
  background: var(--accent-color);
  color: white;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 50px;
}

.btn-send:hover:not(:disabled) {
  background: var(--accent-hover);
  transform: translateY(-1px);
}

.btn-send:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-send svg {
  width: 20px;
  height: 20px;
}

.message-content :deep(p) {
  margin: 0 0 8px 0;
}

.message-content :deep(p:last-child) {
  margin-bottom: 0;
}

.group-messages::-webkit-scrollbar,
.persons-list::-webkit-scrollbar {
  width: 6px;
}

.group-messages::-webkit-scrollbar-track,
.persons-list::-webkit-scrollbar-track {
  background: transparent;
}

.group-messages::-webkit-scrollbar-thumb,
.persons-list::-webkit-scrollbar-thumb {
  background: var(--border-color);
  border-radius: 3px;
}

.group-messages::-webkit-scrollbar-thumb:hover,
.persons-list::-webkit-scrollbar-thumb:hover,
.group-list-content::-webkit-scrollbar-thumb:hover {
  background: var(--text-muted);
}

.group-list-content::-webkit-scrollbar {
  width: 6px;
}

.group-list-content::-webkit-scrollbar-track {
  background: transparent;
}

.group-list-content::-webkit-scrollbar-thumb {
  background: var(--border-color);
  border-radius: 3px;
}

.modal-content .input-group-name {
  width: 100%;
  padding: 10px 14px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: var(--bg-secondary);
  color: var(--text-primary);
  font-size: 0.95em;
  margin-bottom: 16px;
}

/* 编辑群聊名称按钮 */
.edit-group-name-btn {
  background: none;
  border: none;
  color: var(--primary-color);
  font-size: 1em;
  margin-left: 8px;
  cursor: pointer;
  vertical-align: middle;
  transition: color 0.2s;
}
.edit-group-name-btn:hover {
  color: var(--accent-color);
}

.edit-group-name-input {
  width: 87%;
  padding: 10px 14px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: var(--bg-secondary);
  color: var(--text-primary);
  font-size: 1em;
  margin-bottom: 16px;
}

/* 群聊初始化加载提示 */
.loading-overlay {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  color: white;
  font-size: 1.2em;
}

.spinner {
  width: 40px;
  height: 40px;
  border: 4px solid rgba(255, 255, 255, 0.3);
  border-top-color: white;
  border-radius: 50%;
  animation: spin 1s linear infinite;
  margin-bottom: 16px;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
