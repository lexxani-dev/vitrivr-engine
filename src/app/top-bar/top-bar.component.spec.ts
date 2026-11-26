import {TestBed} from '@angular/core/testing';
import {RouterTestingModule} from '@angular/router/testing';
import {MatToolbarModule} from '@angular/material/toolbar';
import {MatButtonModule} from '@angular/material/button';
import {MatIconModule} from '@angular/material/icon';
import {TopBarComponent} from './top-bar.component';

describe('Vitrivr navigation', () => {
  it('links the project identity back to search', async () => {
    await TestBed.configureTestingModule({
      imports: [RouterTestingModule, MatToolbarModule, MatButtonModule, MatIconModule],
      declarations: [TopBarComponent]
    }).compileComponents();
    const fixture = TestBed.createComponent(TopBarComponent);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.brand').getAttribute('href')).toBe('/search');
    expect(fixture.nativeElement.querySelector('.brand').textContent).toContain('Vitrivr');
  });
});
