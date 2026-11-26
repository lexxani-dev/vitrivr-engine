import {NgModule} from '@angular/core';
import {BrowserModule} from '@angular/platform-browser';
import {BrowserAnimationsModule} from '@angular/platform-browser/animations';
import {FormsModule} from '@angular/forms';
import {HttpClientModule} from '@angular/common/http';
import {MatToolbarModule} from '@angular/material/toolbar';
import {MatIconModule} from '@angular/material/icon';
import {MatButtonModule} from '@angular/material/button';
import {MatProgressBarModule} from '@angular/material/progress-bar';
import {MatFormFieldModule} from '@angular/material/form-field';
import {MatInputModule} from '@angular/material/input';
import {MatSelectModule} from '@angular/material/select';
import {MatCardModule} from '@angular/material/card';
import {MatTabsModule} from '@angular/material/tabs';
import {MatExpansionModule} from '@angular/material/expansion';
import {MatSliderModule} from '@angular/material/slider';
import {AppRoutingModule} from './app-routing.module';
import {AppComponent} from './app.component';
import {TopBarComponent} from './top-bar/top-bar.component';
import {ResultDisplayComponent} from './result-display/result-display.component';
import {ResultTileComponent} from './result-tile/result-tile.component';
import {VideoSearchComponent} from './video-search/video-search.component';
import {VideoAnalysisComponent} from './video-analysis/video-analysis.component';

@NgModule({
  declarations: [AppComponent, TopBarComponent, ResultDisplayComponent, ResultTileComponent, VideoSearchComponent, VideoAnalysisComponent],
  imports: [BrowserModule, BrowserAnimationsModule, FormsModule, HttpClientModule, AppRoutingModule,
    MatToolbarModule, MatIconModule, MatButtonModule, MatProgressBarModule, MatFormFieldModule,
    MatInputModule, MatSelectModule, MatCardModule, MatTabsModule, MatExpansionModule, MatSliderModule],
  bootstrap: [AppComponent]
})
export class AppModule {}
