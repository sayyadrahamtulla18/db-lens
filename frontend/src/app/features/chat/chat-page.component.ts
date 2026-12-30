import { Component, inject, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ChatService } from '../../core/services/chat.service';
import { ChatDrawerComponent } from '../../shared/components/chat-drawer/chat-drawer.component';

@Component({
  selector: 'app-chat-page',
  standalone: true,
  imports: [CommonModule, ChatDrawerComponent],
  template: `
    <div style="min-height: calc(100vh - 60px);">
      <app-chat-drawer></app-chat-drawer>
    </div>
  `
})
export class ChatPageComponent implements OnInit {
  private chatService = inject(ChatService);

  ngOnInit(): void {
    this.chatService.openDrawer('team');
  }
}
