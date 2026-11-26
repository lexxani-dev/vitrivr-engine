import {VideoSearchComponent} from './video-search/video-search.component';
import {VideoAnalysisComponent} from './video-analysis/video-analysis.component';
import { NgModule } from '@angular/core';
import { RouterModule, Routes } from '@angular/router';

const routes: Routes = [
  {path: '', redirectTo: 'search', pathMatch: 'full'},
  {path: 'search', component: VideoSearchComponent},
  {path: 'video/:videoId', component: VideoAnalysisComponent},
  {path: 'analysis', redirectTo: 'search', pathMatch: 'full'},
  {path: 'analysis/:videoId', redirectTo: 'video/:videoId', pathMatch: 'full'},
  {path: '**', redirectTo: 'search'}
];

@NgModule({
  imports: [RouterModule.forRoot(routes)],
  exports: [RouterModule]
})
export class AppRoutingModule { }
