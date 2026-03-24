import { HttpErrorResponse } from '@angular/common/http';
import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatChipsModule } from '@angular/material/chips';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { PageEvent, MatPaginatorModule } from '@angular/material/paginator';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatTableModule } from '@angular/material/table';

import { ItemSummary } from '../../core/models/item.models';
import { ItemService } from '../../core/services/item.service';

@Component({
  selector: 'app-dashboard',
  imports: [
    CommonModule,
    ReactiveFormsModule,
    RouterLink,
    MatButtonModule,
    MatCardModule,
    MatChipsModule,
    MatFormFieldModule,
    MatInputModule,
    MatPaginatorModule,
    MatProgressSpinnerModule,
    MatTableModule
  ],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.scss'
})
export class DashboardComponent implements OnInit {
  private readonly itemService = inject(ItemService);

  protected readonly displayedColumns = ['itemId', 'name', 'station', 'actions'];
  protected readonly pageSizeOptions = [10, 20, 50];

  protected readonly items = signal<ItemSummary[]>([]);
  protected readonly error = signal<string | null>(null);
  protected readonly isLoading = signal(false);
  protected readonly pageIndex = signal(0);
  protected readonly pageSize = signal(20);
  protected readonly totalElements = signal(0);

  protected readonly searchForm = new FormGroup({
    name: new FormControl('', { nonNullable: true }),
    station: new FormControl('', { nonNullable: true })
  });

  ngOnInit(): void {
    this.loadItems();
  }

  protected onSearch(): void {
    this.pageIndex.set(0);
    this.loadItems();
  }

  protected onClear(): void {
    this.searchForm.reset({
      name: '',
      station: ''
    });
    this.pageIndex.set(0);
    this.loadItems();
  }

  protected onPageChange(event: PageEvent): void {
    this.pageIndex.set(event.pageIndex);
    this.pageSize.set(event.pageSize);
    this.loadItems();
  }

  private loadItems(): void {
    this.isLoading.set(true);
    this.error.set(null);

    const { name, station } = this.searchForm.getRawValue();
    const hasFilters = Boolean(name.trim() || station.trim());
    const page = this.pageIndex();
    const size = this.pageSize();
    const request$ = hasFilters
      ? this.itemService.searchItems({ name, station, page, size })
      : this.itemService.getItems(page, size);

    request$.subscribe({
      next: (response) => {
        this.items.set(response.content);
        this.totalElements.set(response.totalElements);
        this.pageIndex.set(response.page);
        this.pageSize.set(response.size);
        this.isLoading.set(false);
      },
      error: (error) => {
        this.items.set([]);
        this.totalElements.set(0);
        this.error.set(this.extractError(error));
        this.isLoading.set(false);
      }
    });
  }

  private extractError(error: unknown): string {
    if (error instanceof HttpErrorResponse) {
      return error.error?.message ?? 'No se pudo cargar la lista de ítems.';
    }
    return 'No se pudo cargar la lista de ítems.';
  }
}
