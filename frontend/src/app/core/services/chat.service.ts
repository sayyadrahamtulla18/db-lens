import { Injectable, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, tap } from 'rxjs';
import { getEngineApiBase } from '../config/api-endpoints';

export interface ProjectChatMessage {
  id: number;
  project_id: number;
  sender_id?: number;
  sender_username: string;
  sender_display_name?: string;
  sender_avatar_url?: string;
  message_type: 'text' | 'file' | 'system_event';
  body: string;
  attachment_name?: string;
  attachment_size_bytes?: number;
  attachment_mime?: string;
  created_at: string;
}

export interface DirectConversation {
  user_id: number;
  username: string;
  email: string;
  display_name?: string;
  avatar_url?: string;
  unread_count: number;
  last_message?: string;
  last_at?: string;
}

export interface DirectChatMessage {
  id: number;
  sender_id: number;
  recipient_id: number;
  sender_username: string;
  sender_display_name?: string;
  sender_avatar_url?: string;
  message_type: 'text' | 'file';
  body: string;
  attachment_name?: string;
  attachment_size_bytes?: number;
  attachment_mime?: string;
  is_read: boolean;
  created_at: string;
}

@Injectable({
  providedIn: 'root'
})
export class ChatService {
  private http = inject(HttpClient);
  private baseUrl = getEngineApiBase();

  isOpen = signal(false);
  activeMode = signal<'team' | 'direct'>('team');
  totalUnread = signal(0);

  openDrawer(mode: 'team' | 'direct' = 'team'): void {
    this.activeMode.set(mode);
    this.isOpen.set(true);
  }

  closeDrawer(): void {
    this.isOpen.set(false);
  }

  toggleDrawer(): void {
    this.isOpen.update(v => !v);
  }

  // Team Chat
  getProjectMessages(projectId: number): Observable<ProjectChatMessage[]> {
    return this.http.get<ProjectChatMessage[]>(`${this.baseUrl}/projects/${projectId}/messages`);
  }

  sendProjectMessage(projectId: number, body?: string, file?: File): Observable<ProjectChatMessage> {
    const fd = new FormData();
    if (body) fd.append('body', body);
    if (file) fd.append('file', file, file.name);
    return this.http.post<ProjectChatMessage>(`${this.baseUrl}/projects/${projectId}/messages`, fd);
  }

  downloadProjectAttachment(projectId: number, msgId: number): Observable<Blob> {
    return this.http.get(`${this.baseUrl}/projects/${projectId}/messages/${msgId}/download`, {
      responseType: 'blob'
    });
  }

  // Individual 1-on-1 Direct Chat
  getConversations(): Observable<{ total_unread: number; conversations: DirectConversation[] }> {
    return this.http.get<{ total_unread: number; conversations: DirectConversation[] }>(
      `${this.baseUrl}/chat/conversations`
    ).pipe(
      tap(res => this.totalUnread.set(res.total_unread || 0))
    );
  }

  getDirectMessages(peerId: number): Observable<DirectChatMessage[]> {
    return this.http.get<DirectChatMessage[]>(`${this.baseUrl}/chat/direct/${peerId}/messages`);
  }

  sendDirectMessage(peerId: number, body?: string, file?: File): Observable<DirectChatMessage> {
    const fd = new FormData();
    if (body) fd.append('body', body);
    if (file) fd.append('file', file, file.name);
    return this.http.post<DirectChatMessage>(`${this.baseUrl}/chat/direct/${peerId}/messages`, fd);
  }

  downloadDirectAttachment(msgId: number): Observable<Blob> {
    return this.http.get(`${this.baseUrl}/chat/direct/messages/${msgId}/download`, {
      responseType: 'blob'
    });
  }
}
