import React, { useState, useEffect } from 'react';
import { Search, Filter, Camera, MapPin, Calendar, Sparkles, ArrowRight, Eye, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Select';
import { Badge } from '@/components/ui/Badge';
import { CATEGORIES, INDIAN_STATES, TELANGANA_DISTRICTS, AP_DISTRICTS, resolveImageUrl } from '@/lib/constants';
import { api } from '@/services/api';
import { CategoryOption, reportService } from '@/services/report.service';
import { resolveDiscoverCategoryFilter } from '@/lib/categoryFilter';
import { canClaimReport } from '@/lib/claimEligibility';
import { useAuthStore } from '@/stores/authStore';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';

export const DiscoverPage: React.FC = () => {
  const { user } = useAuthStore();
  const [query, setQuery] = useState('');
  const [type, setType] = useState('all');
  const [category, setCategory] = useState('all');
  const [categories, setCategories] = useState<CategoryOption[]>([]);
  const [categoriesLoaded, setCategoriesLoaded] = useState(false);
  const [state, setState] = useState('Telangana');
  const [district, setDistrict] = useState('all');
  const [reports, setReports] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    const loadCategories = async () => {
      try {
        const cats = await reportService.getCategories();
        if (!active) return;
        setCategories(cats);
        setCategory((prev) => {
          if (prev === 'all' || cats.length === 0) return prev;
          const resolution = resolveDiscoverCategoryFilter(prev, cats, true);
          return resolution.status === 'resolved' ? resolution.categoryId : prev;
        });
        setCategoriesLoaded(true);
      } catch {
        if (active) {
          setCategoriesLoaded(true);
        }
      }
    };
    loadCategories();
    return () => {
      active = false;
    };
  }, []);

  const fetchReports = async () => {
    const categoryResolution = resolveDiscoverCategoryFilter(category, categories, categoriesLoaded);
    if (categoryResolution.status === 'waiting') {
      return;
    }
    if (categoryResolution.status === 'unresolved') {
      setReports([]);
      setLoading(false);
      return;
    }

    setLoading(true);
    try {
      const categoryIdParam =
        categoryResolution.status === 'resolved' ? categoryResolution.categoryId : undefined;

      const res = await api.get('/reports/', {
        params: {
          search: query || undefined,
          type: type !== 'all' ? type : undefined,
          category_id: categoryIdParam,
          state: state !== 'all' ? state : undefined,
          district: district !== 'all' ? district : undefined,
          page_size: 30,
        },
      });
      const items = res.data.items || (Array.isArray(res.data) ? res.data : []);
      setReports(items);
    } catch (err: any) {
      setReports([]);
      toast.error(err.response?.data?.message || err.response?.data?.detail || 'Failed to load active listings.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReports();
  }, [type, state, district, category, categoriesLoaded, categories]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    fetchReports();
  };

  const districts = state === 'Telangana' ? TELANGANA_DISTRICTS : AP_DISTRICTS;

  return (
    <div className="space-y-8 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Regional Discovery Feed
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            Discover Active Listings
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Search publicly recorded lost and found belongings across transit corridors in Telangana and Andhra Pradesh.
          </p>
        </div>

        <Link to="/dashboard/report-found">
          <Button variant="primary" size="sm" className="font-bold flex items-center gap-1.5 shadow-md text-xs">
            <Sparkles className="w-4 h-4" />
            <span>Report Found Belonging</span>
          </Button>
        </Link>
      </div>

      {/* Filter and Search Bar */}
      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 shadow-2xl space-y-4">
        <form onSubmit={handleSearchSubmit} className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-[#E9C68A]" />
            <input
              type="text"
              placeholder="Search by keywords, brand, model, color, or station..."
              className="w-full rounded-2xl border border-[#A77A67]/40 bg-[#24151D] py-2.5 pl-11 pr-4 text-sm text-[#F4EAD8] placeholder:text-[#A77A67]/70 focus:border-[#E9C68A] focus:outline-none focus:ring-1 focus:ring-[#E9C68A]/30"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <Button type="submit" variant="primary" size="sm" className="font-bold text-xs">
            Search Feed
          </Button>
        </form>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2 border-t border-[#A77A67]/20">
          <Select
            label="Listing Type"
            value={type}
            onChange={(e) => setType(e.target.value)}
            options={[
              { value: 'all', label: 'All Item Types' },
              { value: 'lost', label: 'Lost Items' },
              { value: 'found', label: 'Found Items' },
            ]}
          />
          <Select
            label="State"
            value={state}
            onChange={(e) => {
              setState(e.target.value);
              setDistrict('all');
            }}
            options={[
              { value: 'all', label: 'All States' },
              { value: 'Telangana', label: 'Telangana' },
              { value: 'Andhra Pradesh', label: 'Andhra Pradesh' },
            ]}
          />
          <Select
            label="District / Corridor"
            value={district}
            onChange={(e) => setDistrict(e.target.value)}
            options={[
              { value: 'all', label: 'All Districts' },
              ...districts.map((d) => ({ value: d, label: d })),
            ]}
          />
          <Select
            label="Category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            options={[
              { value: 'all', label: 'All Categories' },
              ...(categories.length > 0 ? categories : CATEGORIES).map((c) => ({
                value: c.id,
                label: c.name,
              })),
            ]}
          />
        </div>
      </div>

      {/* Grid of Results */}
      <div>
        {loading ? (
          <div className="py-16 text-center text-[#DCC5A3]/70">
            <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
            <p className="mt-3 text-sm">Searching corridor registry...</p>
          </div>
        ) : reports.length === 0 ? (
          <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-12 text-center space-y-4 shadow-2xl">
            <Search className="w-12 h-12 text-[#E9C68A] mx-auto opacity-70" />
            <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">No Incident Reports Matching Query</h3>
            <p className="text-xs text-[#DCC5A3]/80 max-w-md mx-auto">
              We couldn't find active reports matching your criteria. Try loosening filters or submit a new report to notify the network.
            </p>
            <div className="flex items-center justify-center gap-3 pt-2">
              <Button 
                variant="outline" 
                size="sm" 
                onClick={() => {
                  setQuery('');
                  setType('all');
                  setCategory('all');
                  setDistrict('all');
                  setState('all');
                }}
              >
                Reset Filters
              </Button>
              <Link to="/dashboard/report-lost">
                <Button variant="primary" size="sm">
                  Report Lost Belonging
                </Button>
              </Link>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {reports.map((item, idx) => {
              const surfaceClass = idx % 4 === 0 
                ? 'bg-[#512638] border-[#A77A67]/50' 
                : idx % 4 === 1 
                ? 'bg-[#29443B] border-[#E9C68A]/40' 
                : idx % 4 === 2 
                ? 'bg-[#302333] border-[#9C5263]/60' 
                : 'bg-[#351C2B] border-[#A77A67]/50';

              const primaryPhoto =
                Array.isArray(item.photographs) && item.photographs.length > 0
                  ? item.photographs.find((p: any) => p.is_primary) || item.photographs[0]
                  : null;
              const primaryPhotoUrl = primaryPhoto
                ? resolveImageUrl(primaryPhoto.thumbnail_url || primaryPhoto.file_url)
                : undefined;

              return (
                <div
                  key={item.id}
                  className={`rounded-3xl border-2 p-6 shadow-2xl flex flex-col justify-between transition-all hover:scale-[1.01] ${surfaceClass}`}
                >
                  <div>
                    {primaryPhotoUrl && (
                      <div className="mb-4 rounded-2xl overflow-hidden border border-white/10 bg-[#24151D] h-40">
                        <img
                          src={primaryPhotoUrl}
                          alt={item.item_name || item.title || 'Report photograph'}
                          className="w-full h-full object-cover"
                        />
                      </div>
                    )}
                    <div className="flex items-center justify-between mb-4">
                      <Badge variant={item.type === 'lost' ? 'danger' : 'forest'} className="text-[11px] font-semibold">
                        {item.type?.toUpperCase()}
                      </Badge>
                      {Number(item.reward_amount) > 0 && (
                        <Badge variant="gold" className="text-[11px] font-mono font-bold">
                          ₹{item.reward_amount} Bounty
                        </Badge>
                      )}
                    </div>

                    <h3 className="text-xl font-serif font-bold text-[#F4EAD8] mb-2 leading-snug">
                      {item.item_name || item.title}
                    </h3>

                    <p className="text-xs text-[#DCC5A3]/80 line-clamp-2 mb-4 leading-relaxed">
                      {item.description || 'Verified item recorded with confidential proof challenge parameters in local transit jurisdiction.'}
                    </p>

                    <div className="space-y-1.5 text-xs text-[#DCC5A3]/70 pt-2 border-t border-white/10 mb-5">
                      <div className="flex items-center gap-2">
                        <MapPin className="w-3.5 h-3.5 text-[#E9C68A] shrink-0" />
                        <span>{item.landmark || item.area || 'Transit Station'}, {item.district || item.state}</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <Calendar className="w-3.5 h-3.5 text-[#E9C68A] shrink-0" />
                        <span>{item.event_date ? new Date(item.event_date).toLocaleDateString() : 'Recent Report'}</span>
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-1 border-t border-white/10">
                    <span className="text-[11px] text-[#E9C68A] font-semibold flex items-center gap-1">
                      <ShieldCheck className="w-3.5 h-3.5" />
                      <span>Zero-Knowledge Protected</span>
                    </span>
                    {item.type === 'found' ? (
                      canClaimReport(item, user?.id) ? (
                        <Link to={`/dashboard/claims?found_report_id=${encodeURIComponent(item.id)}`}>
                          <Button variant="primary" size="sm" className="font-bold flex items-center gap-1.5 text-xs">
                            <span>Claim Item</span>
                            <ArrowRight className="w-3.5 h-3.5" />
                          </Button>
                        </Link>
                      ) : (
                        <Badge variant="gold" className="text-[10px] font-semibold">
                          Your Report
                        </Badge>
                      )
                    ) : (
                      <Link to="/dashboard/matches">
                        <Button variant="primary" size="sm" className="font-bold flex items-center gap-1.5 text-xs">
                          <span>Match Item</span>
                          <ArrowRight className="w-3.5 h-3.5" />
                        </Button>
                      </Link>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

    </div>
  );
};
