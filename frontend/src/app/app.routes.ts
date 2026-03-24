import { Routes } from '@angular/router';

import { DashboardComponent } from './features/dashboard/dashboard.component';
import { ItemDetailComponent } from './features/item-detail/item-detail.component';

export const routes: Routes = [
  {
    path: '',
    component: DashboardComponent,
    title: 'Terraria Crafting Atlas'
  },
  {
    path: 'items/:itemId',
    component: ItemDetailComponent,
    title: 'Detalle del item'
  },
  {
    path: '**',
    redirectTo: ''
  }
];
