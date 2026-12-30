import { Component, inject, OnDestroy, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { interval, Subscription } from 'rxjs';
import {
  ChatService,
  DirectChatMessage,
  DirectConversation,
  ProjectChatMessage
} from '../../../core/services/chat.service';
import { ProjectService } from '../../../core/services/project.service';
import { AuthService } from '../../../core/services/auth.service';
import { Project } from '../../../core/models/project.models';
import { resolveEngineAssetUrl } from '../../../core/config/api-endpoints';

@Component({
  selector: 'app-chat-drawer',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="chat-backdrop" *ngIf="chatService.isOpen()" (click)="chatService.closeDrawer()"></div>

    <aside class="chat-drawer" [class.fullscreen]="isFullScreen" *ngIf="chatService.isOpen()" (click)="$event.stopPropagation()">
      <header class="chat-head">
        <div class="chat-tabs">
          <button
            type="button"
            class="chat-tab"
            [class.active]="chatService.activeMode() === 'team'"
            (click)="switchMode('team')"
          >
            👥 Team Chat
          </button>
          <button
            type="button"
            class="chat-tab"
            [class.active]="chatService.activeMode() === 'direct'"
            (click)="switchMode('direct')"
          >
            💬 Direct Chat
            <span class="tab-badge" *ngIf="chatService.totalUnread() > 0">{{ chatService.totalUnread() }}</span>
          </button>
        </div>
        <div class="chat-head-actions">
          <button
            type="button"
            class="btn-head-icon"
            (click)="isFullScreen = !isFullScreen"
            [title]="isFullScreen ? 'Exit Full Tab' : 'Expand to Full Tab'"
            aria-label="Toggle Full Tab"
          >
            <svg *ngIf="!isFullScreen" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
              <polyline points="15 3 21 3 21 9"></polyline>
              <polyline points="9 21 3 21 3 15"></polyline>
              <line x1="21" y1="3" x2="14" y2="10"></line>
              <line x1="3" y1="21" x2="10" y2="14"></line>
            </svg>
            <svg *ngIf="isFullScreen" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
              <polyline points="4 14 10 14 10 20"></polyline>
              <polyline points="20 10 14 10 14 4"></polyline>
              <line x1="14" y1="10" x2="21" y2="3"></line>
              <line x1="3" y1="21" x2="10" y2="14"></line>
            </svg>
          </button>
          <button
            type="button"
            class="btn-head-icon"
            (click)="openInNewTab()"
            title="Open Chat in New Chrome Tab"
            aria-label="Open Chat in New Chrome Tab"
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path>
              <polyline points="15 3 21 3 21 9"></polyline>
              <line x1="10" y1="14" x2="21" y2="3"></line>
            </svg>
          </button>
          <button type="button" class="btn-head-icon" (click)="chatService.closeDrawer()" title="Close Chat" aria-label="Close Chat">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
              <line x1="18" y1="6" x2="6" y2="18"></line>
              <line x1="6" y1="6" x2="18" y2="18"></line>
            </svg>
          </button>
        </div>
      </header>

      <!-- TEAM CHAT MODE -->
      <div class="chat-body" *ngIf="chatService.activeMode() === 'team'">
        <div class="chat-selector">
          <select [(ngModel)]="selectedProjectId" (ngModelChange)="loadTeamMessages()" class="chat-select">
            <option [ngValue]="null">-- Select a Project --</option>
            <option *ngFor="let p of projects" [ngValue]="p.id">{{ p.name }}</option>
          </select>
        </div>

        <div class="messages-scroll" *ngIf="selectedProjectId; else pickProject">
          <div
            class="msg-row"
            *ngFor="let m of teamMessages"
            [class.mine]="m.sender_id === myId"
            [class.system]="m.message_type === 'system_event'"
          >
            <ng-container *ngIf="m.message_type === 'system_event'; else normalTeamMsg">
              <div class="system-event-pill">⚡ {{ m.body }} · {{ formatTime(m.created_at) }}</div>
            </ng-container>

            <ng-template #normalTeamMsg>
              <img *ngIf="avatarUrl(m.sender_avatar_url)" [src]="avatarUrl(m.sender_avatar_url)" class="msg-avatar" alt="" />
              <div *ngIf="!avatarUrl(m.sender_avatar_url)" class="msg-avatar-fallback">
                {{ (m.sender_display_name || m.sender_username || 'U').charAt(0).toUpperCase() }}
              </div>
              <div class="msg-bubble">
                <div class="msg-meta">
                  <strong>{{ m.sender_display_name || m.sender_username }}</strong>
                  <span>{{ formatTime(m.created_at) }}</span>
                </div>
                <ng-container *ngIf="getSticker(m.body) as stk; else teamTextBody">
                  <div class="sticker-bubble">
                    <img [src]="stk.url" [alt]="stk.label" class="sticker-img" (error)="onStickerImgError($event, stk)" />
                    <span class="sticker-fallback" style="display: none;">{{ stk.emoji }}</span>
                  </div>
                </ng-container>
                <ng-template #teamTextBody>
                  <div class="msg-text" *ngIf="m.body">{{ m.body }}</div>
                </ng-template>
                <button
                  type="button"
                  class="attachment-btn"
                  *ngIf="m.attachment_name"
                  (click)="downloadTeamFile(m)"
                >
                  📎 {{ m.attachment_name }} ({{ formatBytes(m.attachment_size_bytes) }})
                </button>
              </div>
            </ng-template>
          </div>
          <div class="empty-chat" *ngIf="teamMessages.length === 0">
            No messages or activity yet in this project. Start the conversation or share a file!
          </div>
        </div>

        <ng-template #pickProject>
          <div class="empty-chat">Select a project above to view team chat, activity, and file transfers.</div>
        </ng-template>
      </div>

      <!-- DIRECT 1-ON-1 CHAT MODE -->
      <div class="chat-body" *ngIf="chatService.activeMode() === 'direct'">
        <div class="chat-selector" *ngIf="!selectedPeer">
          <input
            type="text"
            [(ngModel)]="peerSearch"
            placeholder="Search teammate..."
            class="chat-select"
          />
        </div>

        <!-- Peer List -->
        <div class="peer-list" *ngIf="!selectedPeer">
          <button
            type="button"
            class="peer-item"
            *ngFor="let c of filteredConversations"
            (click)="openDirectChat(c)"
          >
            <img *ngIf="avatarUrl(c.avatar_url)" [src]="avatarUrl(c.avatar_url)" class="msg-avatar" alt="" />
            <div *ngIf="!avatarUrl(c.avatar_url)" class="msg-avatar-fallback">
              {{ (c.display_name || c.username).charAt(0).toUpperCase() }}
            </div>
            <div class="peer-info">
              <div class="peer-name">{{ c.display_name || c.username }}</div>
              <div class="peer-last">{{ c.last_message || c.email }}</div>
            </div>
            <span class="tab-badge" *ngIf="c.unread_count > 0">{{ c.unread_count }}</span>
          </button>
          <div class="empty-chat" *ngIf="filteredConversations.length === 0">No other users found.</div>
        </div>

        <!-- Active 1-on-1 Thread -->
        <ng-container *ngIf="selectedPeer">
          <div class="peer-header">
            <button type="button" class="btn-back" (click)="selectedPeer = null">← Back</button>
            <img *ngIf="avatarUrl(selectedPeer.avatar_url)" [src]="avatarUrl(selectedPeer.avatar_url)" class="msg-avatar" alt="" />
            <strong>{{ selectedPeer.display_name || selectedPeer.username }}</strong>
          </div>

          <div class="messages-scroll">
            <div
              class="msg-row"
              *ngFor="let m of directMessages"
              [class.mine]="m.sender_id === myId"
            >
              <img *ngIf="avatarUrl(m.sender_avatar_url)" [src]="avatarUrl(m.sender_avatar_url)" class="msg-avatar" alt="" />
              <div *ngIf="!avatarUrl(m.sender_avatar_url)" class="msg-avatar-fallback">
                {{ (m.sender_display_name || m.sender_username || 'U').charAt(0).toUpperCase() }}
              </div>
              <div class="msg-bubble">
                <div class="msg-meta">
                  <strong>{{ m.sender_display_name || m.sender_username }}</strong>
                  <span>{{ formatTime(m.created_at) }}</span>
                </div>
                <ng-container *ngIf="getSticker(m.body) as stk; else directTextBody">
                  <div class="sticker-bubble">
                    <img [src]="stk.url" [alt]="stk.label" class="sticker-img" (error)="onStickerImgError($event, stk)" />
                    <span class="sticker-fallback" style="display: none;">{{ stk.emoji }}</span>
                  </div>
                </ng-container>
                <ng-template #directTextBody>
                  <div class="msg-text" *ngIf="m.body">{{ m.body }}</div>
                </ng-template>
                <button
                  type="button"
                  class="attachment-btn"
                  *ngIf="m.attachment_name"
                  (click)="downloadDirectFile(m)"
                >
                  📎 {{ m.attachment_name }} ({{ formatBytes(m.attachment_size_bytes) }})
                </button>
              </div>
            </div>
            <div class="empty-chat" *ngIf="directMessages.length === 0">
              Say hello to {{ selectedPeer.display_name || selectedPeer.username }} or transfer a file!
            </div>
          </div>
        </ng-container>
      </div>

      <!-- Composer -->
      <footer
        class="chat-composer"
        *ngIf="(chatService.activeMode() === 'team' && selectedProjectId) || (chatService.activeMode() === 'direct' && selectedPeer)"
      >
        <!-- Google Noto Open-Source Emoji & Sticker Picker -->
        <div class="emoji-sticker-popover" *ngIf="pickerOpen">
          <div class="picker-tabs">
            <button type="button" class="picker-tab" [class.active]="pickerTab === 'emoji'" (click)="pickerTab = 'emoji'">
              😊 Emojis
            </button>
            <button type="button" class="picker-tab" [class.active]="pickerTab === 'sticker'" (click)="pickerTab = 'sticker'">
              ✨ Stickers (Google Noto)
            </button>
            <button type="button" class="picker-close" (click)="pickerOpen = false">✕</button>
          </div>

          <div *ngIf="pickerTab === 'emoji'">
            <div class="emoji-cat-tabs">
              <button
                type="button"
                class="emoji-cat-btn"
                *ngFor="let cat of emojiCategories"
                [class.active]="activeEmojiCat === cat.key"
                (click)="activeEmojiCat = cat.key"
              >
                {{ cat.label }}
              </button>
            </div>
            <div class="emoji-grid">
              <button type="button" class="emoji-btn" *ngFor="let e of currentCategoryEmojis" (click)="insertEmoji(e)">
                {{ e }}
              </button>
            </div>
          </div>

          <div class="sticker-grid" *ngIf="pickerTab === 'sticker'">
            <button type="button" class="sticker-pick-btn" *ngFor="let s of notoStickers" (click)="sendSticker(s)" [title]="s.label">
              <img [src]="s.url" [alt]="s.label" class="sticker-thumb" (error)="onStickerImgError($event, s)" />
              <span class="sticker-thumb-fallback" style="display: none;">{{ s.emoji }}</span>
              <span class="sticker-label">{{ s.label }}</span>
            </button>
          </div>
        </div>

        <div class="attached-pill" *ngIf="pendingFile">
          <span>📎 {{ pendingFile.name }}</span>
          <button type="button" (click)="pendingFile = null">✕</button>
        </div>
        <div class="composer-row">
          <button type="button" class="btn-attach" (click)="pickerOpen = !pickerOpen" title="Emojis & Google Noto Stickers" aria-label="Emojis and Stickers">
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <circle cx="12" cy="12" r="10"></circle>
              <path d="M8 14s1.5 2 4 2 4-2 4-2"></path>
              <line x1="9" y1="9" x2="9.01" y2="9"></line>
              <line x1="15" y1="9" x2="15.01" y2="9"></line>
            </svg>
          </button>
          <label class="btn-attach" title="Attach file or SQL/data dump (max 25 MB)" aria-label="Attach File">
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"></path>
            </svg>
            <input type="file" hidden (change)="onFilePicked($event)" />
          </label>
          <input
            type="text"
            [(ngModel)]="messageText"
            (keydown.enter)="send()"
            placeholder="Type a message..."
            class="composer-input"
          />
          <button type="button" class="btn-send" (click)="send()" [disabled]="sending || (!messageText.trim() && !pendingFile)">
            Send
          </button>
        </div>
      </footer>
    </aside>
  `,
  styles: [`
    .chat-backdrop {
      position: fixed;
      inset: 0;
      background: rgba(15, 23, 42, 0.35);
      z-index: 1400;
    }
    .chat-drawer {
      position: fixed;
      top: 0;
      right: 0;
      bottom: 0;
      width: 420px;
      max-width: 100vw;
      background: var(--bg-card, #ffffff);
      color: var(--text-primary, #0f172a);
      border-left: 1px solid var(--border-light, #e2e8f0);
      box-shadow: -12px 0 36px rgba(15, 23, 42, 0.22);
      z-index: 1500;
      display: flex;
      flex-direction: column;
      transition: width 0.2s ease;
    }
    .chat-drawer.fullscreen {
      width: 100vw;
      left: 0;
      border-left: none;
    }
    .chat-head-actions {
      display: flex;
      align-items: center;
      gap: 0.35rem;
    }
    .btn-head-icon {
      border: 1px solid var(--border-light, #cbd5e1);
      background: transparent;
      color: inherit;
      border-radius: 7px;
      padding: 3px 8px;
      font-size: 0.85rem;
      cursor: pointer;
    }
    .btn-head-icon:hover {
      background: rgba(37, 99, 235, 0.1);
    }
    .chat-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0.75rem 1rem;
      border-bottom: 1px solid var(--border-light, #e2e8f0);
    }
    .chat-tabs {
      display: flex;
      gap: 0.45rem;
    }
    .chat-tab {
      padding: 0.45rem 0.85rem;
      border-radius: 999px;
      border: 1px solid var(--border-light, #cbd5e1);
      background: transparent;
      color: inherit;
      font-weight: 700;
      font-size: 0.8rem;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .chat-tab.active {
      background: #2563eb;
      border-color: #2563eb;
      color: #ffffff;
    }
    .tab-badge {
      background: #ef4444;
      color: #fff;
      border-radius: 999px;
      padding: 1px 6px;
      font-size: 0.68rem;
      font-weight: 800;
    }
    .btn-close {
      border: none;
      background: transparent;
      color: inherit;
      font-size: 1.1rem;
      cursor: pointer;
    }
    .chat-body {
      flex: 1;
      display: flex;
      flex-direction: column;
      min-height: 0;
    }
    .chat-selector {
      padding: 0.75rem 1rem;
      border-bottom: 1px solid var(--border-light, #e2e8f0);
    }
    .chat-select {
      width: 100%;
      padding: 0.5rem 0.75rem;
      border-radius: 8px;
      border: 1px solid var(--border-light, #cbd5e1);
      background: var(--bg-subtle, #f8fafc);
      color: inherit;
      font-size: 0.85rem;
    }
    .messages-scroll, .peer-list {
      flex: 1;
      overflow-y: auto;
      padding: 0.85rem 1rem;
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
    }
    .msg-row {
      display: flex;
      align-items: flex-start;
      gap: 0.55rem;
    }
    .msg-row.mine {
      flex-direction: row-reverse;
    }
    .msg-row.system {
      justify-content: center;
    }
    .system-event-pill {
      font-size: 0.74rem;
      color: #4f46e5;
      background: rgba(99, 102, 241, 0.1);
      padding: 4px 10px;
      border-radius: 999px;
      text-align: center;
    }
    .msg-avatar, .msg-avatar-fallback {
      width: 30px;
      height: 30px;
      border-radius: 50%;
      flex-shrink: 0;
      object-fit: cover;
    }
    .msg-avatar-fallback {
      background: #2563eb;
      color: #fff;
      display: flex;
      align-items: center;
      justify-content: center;
      font-weight: 700;
      font-size: 0.78rem;
    }
    .msg-bubble {
      max-width: 78%;
      padding: 0.55rem 0.75rem;
      border-radius: 12px;
      background: var(--bg-subtle, #f1f5f9);
      font-size: 0.83rem;
    }
    .msg-row.mine .msg-bubble {
      background: rgba(37, 99, 235, 0.14);
    }
    .msg-meta {
      display: flex;
      justify-content: space-between;
      gap: 8px;
      font-size: 0.72rem;
      color: var(--text-muted, #64748b);
      margin-bottom: 2px;
    }
    .msg-text {
      word-break: break-word;
      line-height: 1.4;
    }
    .attachment-btn {
      margin-top: 4px;
      border: 1px solid rgba(37, 99, 235, 0.35);
      background: rgba(37, 99, 235, 0.08);
      color: #2563eb;
      border-radius: 8px;
      padding: 4px 8px;
      font-size: 0.76rem;
      font-weight: 600;
      cursor: pointer;
    }
    .peer-item {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 0.6rem 0.75rem;
      border-radius: 10px;
      border: 1px solid var(--border-light, #e2e8f0);
      background: transparent;
      color: inherit;
      cursor: pointer;
      text-align: left;
    }
    .peer-item:hover {
      background: rgba(37, 99, 235, 0.07);
    }
    .peer-info {
      flex: 1;
      min-width: 0;
    }
    .peer-name {
      font-weight: 700;
      font-size: 0.86rem;
    }
    .peer-last {
      font-size: 0.75rem;
      color: var(--text-muted, #64748b);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .peer-header {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 0.65rem 1rem;
      border-bottom: 1px solid var(--border-light, #e2e8f0);
    }
    .btn-back {
      border: 1px solid var(--border-light, #cbd5e1);
      background: transparent;
      color: inherit;
      border-radius: 6px;
      padding: 3px 8px;
      font-size: 0.78rem;
      cursor: pointer;
    }
    .empty-chat {
      text-align: center;
      font-size: 0.82rem;
      color: var(--text-muted, #64748b);
      padding: 2rem 1rem;
    }
    .chat-composer {
      padding: 0.75rem 1rem;
      border-top: 1px solid var(--border-light, #e2e8f0);
    }
    .attached-pill {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 3px 8px;
      border-radius: 999px;
      background: rgba(37, 99, 235, 0.12);
      font-size: 0.76rem;
      margin-bottom: 6px;
    }
    .attached-pill button {
      border: none;
      background: transparent;
      color: #ef4444;
      cursor: pointer;
      font-weight: 700;
    }
    .composer-row {
      display: flex;
      gap: 6px;
      align-items: center;
    }
    .btn-attach {
      padding: 6px 10px;
      border-radius: 8px;
      border: 1px solid var(--border-light, #cbd5e1);
      cursor: pointer;
      font-size: 0.95rem;
    }
    .composer-input {
      flex: 1;
      padding: 7px 10px;
      border-radius: 8px;
      border: 1px solid var(--border-light, #cbd5e1);
      background: var(--bg-subtle, #f8fafc);
      color: inherit;
      font-size: 0.84rem;
    }
    .btn-send {
      padding: 7px 14px;
      border-radius: 8px;
      border: none;
      background: #2563eb;
      color: #fff;
      font-weight: 700;
      font-size: 0.82rem;
      cursor: pointer;
    }
    .btn-send:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }
    .chat-composer {
      position: relative;
    }
    .emoji-sticker-popover {
      position: absolute;
      bottom: calc(100% + 6px);
      left: 12px;
      right: 12px;
      background: var(--bg-card, #ffffff);
      border: 1px solid var(--border-light, #cbd5e1);
      border-radius: 12px;
      box-shadow: 0 12px 30px rgba(15, 23, 42, 0.2);
      z-index: 30;
      padding: 0.6rem;
    }
    .picker-tabs {
      display: flex;
      align-items: center;
      gap: 0.4rem;
      margin-bottom: 0.5rem;
    }
    .picker-tab {
      border: 1px solid var(--border-light, #cbd5e1);
      background: transparent;
      color: inherit;
      border-radius: 999px;
      padding: 3px 10px;
      font-size: 0.75rem;
      font-weight: 700;
      cursor: pointer;
    }
    .picker-tab.active {
      background: #2563eb;
      border-color: #2563eb;
      color: #fff;
    }
    .picker-close {
      margin-left: auto;
      border: none;
      background: transparent;
      color: inherit;
      cursor: pointer;
    }
    .emoji-cat-tabs {
      display: flex;
      gap: 4px;
      flex-wrap: wrap;
      margin-bottom: 6px;
    }
    .emoji-cat-btn {
      border: 1px solid var(--border-light, #e2e8f0);
      background: transparent;
      color: inherit;
      border-radius: 6px;
      padding: 2px 7px;
      font-size: 0.7rem;
      font-weight: 600;
      cursor: pointer;
    }
    .emoji-cat-btn.active {
      background: rgba(37, 99, 235, 0.14);
      border-color: #2563eb;
      color: #2563eb;
    }
    .emoji-grid {
      display: grid;
      grid-template-columns: repeat(8, 1fr);
      gap: 4px;
      max-height: 170px;
      overflow-y: auto;
    }
    .emoji-btn {
      border: none;
      background: transparent;
      font-size: 1.25rem;
      padding: 4px;
      border-radius: 6px;
      cursor: pointer;
    }
    .emoji-btn:hover {
      background: rgba(37, 99, 235, 0.12);
    }
    .sticker-grid {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 6px;
      max-height: 190px;
      overflow-y: auto;
    }
    .sticker-pick-btn {
      border: 1px solid var(--border-light, #e2e8f0);
      background: var(--bg-subtle, #f8fafc);
      color: inherit;
      border-radius: 10px;
      padding: 6px 4px;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 3px;
      cursor: pointer;
    }
    .sticker-pick-btn:hover {
      border-color: #2563eb;
    }
    .sticker-thumb {
      width: 40px;
      height: 40px;
      object-fit: contain;
    }
    .sticker-thumb-fallback {
      font-size: 1.9rem;
      line-height: 40px;
    }
    .sticker-label {
      font-size: 0.68rem;
      color: var(--text-muted, #64748b);
    }
    .sticker-bubble {
      padding: 4px 0;
    }
    .sticker-img {
      width: 72px;
      height: 72px;
      object-fit: contain;
    }
    .sticker-fallback {
      font-size: 3.2rem;
      line-height: 1.1;
    }
  `]
})
export class ChatDrawerComponent implements OnInit, OnDestroy {
  chatService = inject(ChatService);
  private projectService = inject(ProjectService);
  private authService = inject(AuthService);

  isFullScreen = false;
  pickerOpen = false;
  pickerTab: 'emoji' | 'sticker' = 'emoji';
  activeEmojiCat = 'smileys';

  // Open-source Google Noto Color Emojis grouped by emotion & category
  readonly emojiCategories = [
    {
      key: 'smileys',
      label: '😊 Happy & Love',
      emojis: [
        '😀', '😃', '😄', '😁', '😆', '😅', '🤣', '😂',
        '🙂', '😉', '😊', '😇', '🥰', '😍', '🤩', '😘',
        '😋', '😜', '🤪', '🤗', '🥳', '😎', '🤓', '🧐'
      ]
    },
    {
      key: 'emotions',
      label: '😢 All Emotions',
      emojis: [
        '🤔', '🤫', '😐', '😑', '😶', '🙄', '😏', '😒',
        '😔', '😪', '😴', '😷', '🤒', '🤕', '🤢', '🤮',
        '🥵', '🥶', '🥴', '😵', '🤯', '😕', '😟', '🙁',
        '😮', '😯', '😲', '😳', '🥺', '😦', '😧', '😨',
        '😰', '😥', '😢', '😭', '😱', '😖', '😣', '😞',
        '😓', '😩', '😫', '🥱', '😤', '😡', '😠', '🤬'
      ]
    },
    {
      key: 'gestures',
      label: '👍 Gestures & Hearts',
      emojis: [
        '👍', '👎', '👏', '🙌', '🤝', '🙏', '💪', '✌️',
        '🤞', '👌', '👋', '🫶', '❤️', '🧡', '💛', '💚',
        '💙', '💜', '🖤', '🤍', '💔', '💯', '🔥', '✨',
        '⭐', '🎉', '🎊', '🏆', '👀', '💬', '💫', '🎯'
      ]
    },
    {
      key: 'dev',
      label: '🚀 Dev & DB',
      emojis: [
        '🚀', '⚡', '💡', '🔍', '🛠️', '⚙️', '📦', '🗄️',
        '📊', '📈', '📄', '📁', '🔒', '🔓', '🔑', '🐛',
        '✅', '❌', '⚠️', '⏳', '☕', '💻', '🖥️', '🔗'
      ]
    }
  ];

  get currentCategoryEmojis(): string[] {
    return this.emojiCategories.find(c => c.key === this.activeEmojiCat)?.emojis || [];
  }

  // Open-source Google Noto Animated/Color Stickers (Apache-2.0 via Google Fonts Noto Emoji CDN)
  readonly notoStickers = [
    { id: 'rocket', label: 'Ship It', emoji: '🚀', url: 'https://fonts.gstatic.com/s/e/notoemoji/latest/1f680/512.webp' },
    { id: 'party', label: 'Celebrate', emoji: '🥳', url: 'https://fonts.gstatic.com/s/e/notoemoji/latest/1f973/512.webp' },
    { id: 'thumbs_up', label: 'Approved', emoji: '👍', url: 'https://fonts.gstatic.com/s/e/notoemoji/latest/1f44d/512.webp' },
    { id: 'fire', label: 'On Fire', emoji: '🔥', url: 'https://fonts.gstatic.com/s/e/notoemoji/latest/1f525/512.webp' },
    { id: '100', label: '100%', emoji: '💯', url: 'https://fonts.gstatic.com/s/e/notoemoji/latest/1f4af/512.webp' },
    { id: 'clap', label: 'Well Done', emoji: '👏', url: 'https://fonts.gstatic.com/s/e/notoemoji/latest/1f44f/512.webp' },
    { id: 'tada', label: 'Synced!', emoji: '🎉', url: 'https://fonts.gstatic.com/s/e/notoemoji/latest/1f389/512.webp' },
    { id: 'coffee', label: 'Coffee', emoji: '☕', url: 'https://fonts.gstatic.com/s/e/notoemoji/latest/2615/512.webp' },
    { id: 'laugh', label: 'LOL', emoji: '😂', url: 'https://fonts.gstatic.com/s/e/notoemoji/latest/1f602/512.webp' },
    { id: 'love', label: 'Love It', emoji: '😍', url: 'https://fonts.gstatic.com/s/e/notoemoji/latest/1f60d/512.webp' },
    { id: 'mind_blown', label: 'Whoa!', emoji: '🤯', url: 'https://fonts.gstatic.com/s/e/notoemoji/latest/1f92f/512.webp' },
    { id: 'cry', label: 'Sad', emoji: '😭', url: 'https://fonts.gstatic.com/s/e/notoemoji/latest/1f62d/512.webp' }
  ];

  projects: Project[] = [];
  selectedProjectId: number | null = null;
  teamMessages: ProjectChatMessage[] = [];

  conversations: DirectConversation[] = [];
  peerSearch = '';
  selectedPeer: DirectConversation | null = null;
  directMessages: DirectChatMessage[] = [];

  messageText = '';
  pendingFile: File | null = null;
  sending = false;

  private pollSub: Subscription | null = null;

  get myId(): number | undefined {
    return this.authService.currentUser()?.id;
  }

  ngOnInit(): void {
    this.loadProjects();
    this.loadConversations();
    this.pollSub = interval(4000).subscribe(() => {
      if (!this.authService.isAuthenticated()) return;
      this.loadConversations();
      if (this.chatService.isOpen()) {
        if (this.chatService.activeMode() === 'team' && this.selectedProjectId) {
          this.loadTeamMessages();
        } else if (this.chatService.activeMode() === 'direct' && this.selectedPeer) {
          this.loadDirectMessages();
        }
      }
    });
  }

  ngOnDestroy(): void {
    this.pollSub?.unsubscribe();
  }

  switchMode(mode: 'team' | 'direct'): void {
    this.chatService.activeMode.set(mode);
    if (mode === 'team') {
      this.loadProjects();
    } else {
      this.loadConversations();
    }
  }

  loadProjects(): void {
    this.projectService.getProjects().subscribe({
      next: (res) => {
        this.projects = res || [];
        if (!this.selectedProjectId && this.projects.length > 0) {
          this.selectedProjectId = this.projects[0].id;
          this.loadTeamMessages();
        }
      },
      error: () => {}
    });
  }

  loadTeamMessages(): void {
    if (!this.selectedProjectId) return;
    this.chatService.getProjectMessages(this.selectedProjectId).subscribe({
      next: (msgs) => (this.teamMessages = msgs || []),
      error: () => {}
    });
  }

  loadConversations(): void {
    this.chatService.getConversations().subscribe({
      next: (res) => (this.conversations = res?.conversations || []),
      error: () => {}
    });
  }

  get filteredConversations(): DirectConversation[] {
    const q = this.peerSearch.trim().toLowerCase();
    if (!q) return this.conversations;
    return this.conversations.filter(
      c =>
        c.username.toLowerCase().includes(q) ||
        (c.display_name || '').toLowerCase().includes(q) ||
        c.email.toLowerCase().includes(q)
    );
  }

  openDirectChat(c: DirectConversation): void {
    this.selectedPeer = c;
    c.unread_count = 0;
    this.loadDirectMessages();
  }

  loadDirectMessages(): void {
    if (!this.selectedPeer) return;
    this.chatService.getDirectMessages(this.selectedPeer.user_id).subscribe({
      next: (msgs) => (this.directMessages = msgs || []),
      error: () => {}
    });
  }

  onFilePicked(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (input.files && input.files.length > 0) {
      this.pendingFile = input.files[0];
    }
  }

  send(): void {
    if (this.sending) return;
    const text = this.messageText.trim();
    const file = this.pendingFile ?? undefined;
    if (!text && !file) return;

    this.sending = true;
    if (this.chatService.activeMode() === 'team' && this.selectedProjectId) {
      this.chatService.sendProjectMessage(this.selectedProjectId, text || undefined, file).subscribe({
        next: (msg) => {
          this.sending = false;
          this.teamMessages.push(msg);
          this.messageText = '';
          this.pendingFile = null;
        },
        error: () => (this.sending = false)
      });
    } else if (this.chatService.activeMode() === 'direct' && this.selectedPeer) {
      this.chatService.sendDirectMessage(this.selectedPeer.user_id, text || undefined, file).subscribe({
        next: (msg) => {
          this.sending = false;
          this.directMessages.push(msg);
          this.messageText = '';
          this.pendingFile = null;
        },
        error: () => (this.sending = false)
      });
    } else {
      this.sending = false;
    }
  }

  downloadTeamFile(m: ProjectChatMessage): void {
    if (!this.selectedProjectId) return;
    this.chatService.downloadProjectAttachment(this.selectedProjectId, m.id).subscribe({
      next: (blob) => this.saveBlob(blob, m.attachment_name || 'attachment')
    });
  }

  downloadDirectFile(m: DirectChatMessage): void {
    this.chatService.downloadDirectAttachment(m.id).subscribe({
      next: (blob) => this.saveBlob(blob, m.attachment_name || 'attachment')
    });
  }

  private saveBlob(blob: Blob, filename: string): void {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }

  avatarUrl(url?: string | null): string | null {
    return resolveEngineAssetUrl(url);
  }

  formatTime(iso: string): string {
    const d = new Date(iso);
    return isNaN(d.getTime()) ? '' : d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  }

  formatBytes(bytes?: number): string {
    if (!bytes) return '0 B';
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  openInNewTab(): void {
    if (typeof window !== 'undefined') {
      window.open('/chat', '_blank');
    }
  }

  insertEmoji(emoji: string): void {
    this.messageText = `${this.messageText}${emoji}`;
  }

  sendSticker(sticker: { id: string; label: string; emoji: string; url: string }): void {
    this.pickerOpen = false;
    this.messageText = `[sticker:${sticker.id}]`;
    this.send();
  }

  getSticker(body?: string) {
    if (!body) return null;
    const match = body.trim().match(/^\[sticker:([a-z0-9_]+)\]$/);
    if (!match) return null;
    return this.notoStickers.find(s => s.id === match[1]) || null;
  }

  onStickerImgError(event: Event, sticker: { emoji: string }): void {
    const img = event.target as HTMLImageElement;
    img.style.display = 'none';
    const next = img.nextElementSibling as HTMLElement | null;
    if (next) {
      next.style.display = 'inline-block';
      next.textContent = sticker.emoji;
    }
  }
}
