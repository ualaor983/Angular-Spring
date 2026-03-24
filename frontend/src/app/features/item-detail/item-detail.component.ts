import { HttpErrorResponse } from '@angular/common/http';
import { CommonModule } from '@angular/common';
import { Component, DestroyRef, OnInit, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatChipsModule } from '@angular/material/chips';
import { MatDividerModule } from '@angular/material/divider';
import { MatListModule } from '@angular/material/list';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { filter, map, switchMap, tap } from 'rxjs';

import { ItemDetail } from '../../core/models/item.models';
import { ItemService } from '../../core/services/item.service';

@Component({
  selector: 'app-item-detail',
  imports: [
    CommonModule,
    RouterLink,
    MatButtonModule,
    MatCardModule,
    MatChipsModule,
    MatDividerModule,
    MatListModule,
    MatProgressSpinnerModule
  ],
  templateUrl: './item-detail.component.html',
  styleUrl: './item-detail.component.scss'
})
export class ItemDetailComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly itemService = inject(ItemService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly item = signal<ItemDetail | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly isLoading = signal(true);

  ngOnInit(): void {
    this.route.paramMap
      .pipe(
        map((params) => Number(params.get('itemId'))),
        filter((itemId) => Number.isInteger(itemId) && itemId > 0),
        tap(() => {
          this.isLoading.set(true);
          this.error.set(null);
        }),
        switchMap((itemId) => this.itemService.getItemById(itemId)),
        takeUntilDestroyed(this.destroyRef)
      )
      .subscribe({
        next: (item) => {
          this.item.set(item);
          this.isLoading.set(false);
        },
        error: (error) => {
          this.item.set(null);
          this.error.set(this.extractError(error));
          this.isLoading.set(false);
        }
      });
  }

  private extractError(error: unknown): string {
    if (error instanceof HttpErrorResponse) {
      return error.error?.message ?? 'No se pudo cargar el detalle del ítem.';
    }
    return 'No se pudo cargar el detalle del ítem.';
  }
}
